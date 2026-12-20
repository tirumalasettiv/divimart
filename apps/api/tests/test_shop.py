"""From an empty cart to a confirmed order, against a real Postgres."""

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.orders import tasks as order_tasks
from tests.shop import Customer, Phone, Worker, execute, move_cutoff, sign_up

pytestmark = pytest.mark.usefixtures("open_shop")


async def reserved(sessions: SessionFactory, sku: str) -> int:
    [(qty,)] = await execute(
        sessions, "SELECT reserved_qty FROM product_variant WHERE sku = :sku", sku=sku
    )
    return int(qty)


async def status_of(customer: Customer, order_id: str) -> str:
    return str((await customer.get(f"/orders/{order_id}")).json()["status"])


async def test_the_catalog_lists_every_pack_in_both_languages(client: AsyncClient) -> None:
    page = (await client.get("/catalog/products?limit=100")).json()

    assert sum(len(p["variants"]) for p in page["items"]) == 11
    rice = page["items"][0]
    assert (rice["name_en"], rice["name_te"]) == ("Sona Masoori Rice", "సోనా మసూరి బియ్యం")
    assert {p["category_slug"]: p["cod_eligible"] for p in page["items"]} == {
        "rice": True,
        "pulses": True,
        "vegetables": False,
    }


async def test_catalog_pages_follow_on_without_gaps_or_repeats(client: AsyncClient) -> None:
    seen: list[str] = []
    cursor = ""
    while True:
        page = (await client.get(f"/catalog/products?limit=3{cursor}")).json()
        seen += [p["slug"] for p in page["items"]]
        if page["next_cursor"] is None:
            break
        cursor = f"&cursor={page['next_cursor']}"

    everything = (await client.get("/catalog/products?limit=100")).json()["items"]
    assert seen == [p["slug"] for p in everything]


async def test_only_the_sold_out_pack_leaves_the_catalog(
    client: AsyncClient, sessions: SessionFactory
) -> None:
    everything = (await client.get("/catalog/products?limit=100")).json()["items"]
    [two_packs] = [p for p in everything if len(p["variants"]) == 2]
    gone, left = two_packs["variants"]
    await execute(
        sessions, "UPDATE product_variant SET stock_qty = 0 WHERE id = :id", id=gone["id"]
    )

    page = (await client.get("/catalog/products?limit=100")).json()

    [listed] = [p for p in page["items"] if p["slug"] == two_packs["slug"]]
    assert [v["id"] for v in listed["variants"]] == [left["id"]]
    assert len(page["items"]) == len(everything)


@pytest.mark.parametrize(
    "sell_out",
    [
        "UPDATE product_variant SET stock_qty = 0 WHERE sku = 'toor-dal-1kg'",
        "UPDATE product_variant SET reserved_qty = stock_qty WHERE sku = 'toor-dal-1kg'",
    ],
    ids=["no stock", "all reserved"],
)
async def test_a_sold_out_product_is_hidden_until_it_is_back(
    client: AsyncClient, sessions: SessionFactory, sell_out: str
) -> None:
    async def listed(query: str) -> bool:
        page = (await client.get(f"/catalog/products?limit=100&{query}")).json()
        return "toor-dal" in [p["slug"] for p in page["items"]]

    places = ("", "category=pulses", "q=toor")
    await execute(sessions, sell_out)
    while_gone = [await listed(query) for query in places]
    await execute(
        sessions,
        "UPDATE product_variant SET stock_qty = 500, reserved_qty = 0 WHERE sku = 'toor-dal-1kg'",
    )

    assert while_gone == [False, False, False]
    assert [await listed(query) for query in places] == [True, True, True]


async def test_the_page_of_a_sold_out_product_still_opens(
    client: AsyncClient, sessions: SessionFactory
) -> None:
    """TC-CAT-11"""
    await execute(sessions, "UPDATE product_variant SET stock_qty = 0 WHERE sku = 'toor-dal-1kg'")

    response = await client.get("/catalog/products/toor-dal")

    assert response.status_code == 200
    assert [v["in_stock"] for v in response.json()["variants"]] == [False]


async def test_a_product_can_override_its_categorys_cod_rule(
    client: AsyncClient, sessions: SessionFactory
) -> None:
    await execute(
        sessions, "UPDATE product SET cod_eligible_override = false WHERE slug = 'toor-dal'"
    )

    items = (await client.get("/catalog/products?category=pulses")).json()["items"]

    assert {p["slug"]: p["cod_eligible"] for p in items} == {
        "toor-dal": False,
        "moong-dal": True,
        "urad-dal": True,
    }


async def test_an_unserved_pincode_can_join_the_waitlist(client: AsyncClient) -> None:
    refused = await client.get("/zones/check?pincode=500001")
    joined = [
        await client.post("/zones/waitlist", json={"mobile": "9876543210", "pincode": "500001"})
        for _ in range(2)
    ]

    assert (refused.status_code, refused.json()["code"]) == (404, "area_not_served")
    assert [r.status_code for r in joined] == [204, 204]


async def test_the_cart_is_priced_by_the_server(customer: Customer) -> None:
    cart = (await customer.fill_cart(sona_masoori_rice_5kg=1, tomato_1kg=2)).json()

    assert cart["item_count"] == 3
    assert (cart["cod_subtotal_paise"], cart["online_subtotal_paise"]) == (34000, 6000)
    assert (cart["delivery_fee_paise"], cart["total_paise"]) == (0, 40000)


async def test_a_small_cart_pays_ten_percent_for_delivery(customer: Customer) -> None:
    cart = (await customer.fill_cart(toor_dal_1kg=1, brinjal_500g=1)).json()

    assert (cart["subtotal_paise"], cart["delivery_fee_paise"]) == (18500, 1850)
    assert cart["free_delivery_gap_paise"] == 11500


async def test_a_price_change_is_shown_and_must_be_seen_before_ordering(
    customer: Customer, sessions: SessionFactory
) -> None:
    await customer.fill_cart(toor_dal_1kg=1)
    await execute(
        sessions,
        "UPDATE product_variant SET price_paise = 17000, mrp_paise = 17000 "
        "WHERE sku = 'toor-dal-1kg'",
    )

    [line] = (await customer.get("/cart")).json()["lines"]
    too_soon = await customer.place_order(pay_all_online=False)
    await customer.post("/checkout/quote")
    after_quote = await customer.place_order(pay_all_online=False)

    assert (line["unit_price_paise"], line["previous_price_paise"]) == (17000, 16000)
    assert too_soon.json()["code"] == "price_changed"
    assert after_quote.json()["subtotal_paise"] == 17000


@pytest.mark.parametrize(
    ("cart", "flagged", "expected"),
    [
        ({"toor_dal_1kg": 2}, False, {True: (32000, 0), False: (0, 32000)}),
        ({"tomato_1kg": 10}, False, {True: (30000, 0)}),
        ({"toor_dal_1kg": 2, "tomato_1kg": 1}, False, {True: (35000, 0), False: (3000, 32000)}),
        ({"toor_dal_1kg": 1}, False, {True: (17600, 0), False: (0, 17600)}),
        ({"toor_dal_1kg": 1, "tomato_1kg": 1}, False, {True: (20900, 0), False: (4900, 16000)}),
        ({"toor_dal_1kg": 2}, True, {True: (32000, 0)}),
    ],
    ids=["rice only", "vegetables only", "mixed", "fee in cash", "fee online", "flagged"],
)
async def test_the_quote_offers_only_the_allowed_ways_to_pay(
    customer: Customer,
    sessions: SessionFactory,
    cart: dict[str, int],
    flagged: bool,
    expected: dict[bool, tuple[int, int]],
) -> None:
    await customer.fill_cart(**cart)
    await execute(sessions, "UPDATE customer_profile SET cod_defaulter = :flag", flag=flagged)

    quote = (await customer.post("/checkout/quote")).json()

    assert {
        o["pay_all_online"]: (o["online_payable_paise"], o["cod_payable_paise"])
        for o in quote["options"]
    } == expected
    assert "defaulter" not in str(quote)


async def test_a_flagged_customer_cannot_order_cash_on_delivery(
    customer: Customer, sessions: SessionFactory
) -> None:
    await customer.fill_cart(toor_dal_1kg=2)
    await execute(sessions, "UPDATE customer_profile SET cod_defaulter = true")

    response = await customer.place_order(pay_all_online=False)

    assert (response.status_code, response.json()["code"]) == (409, "cod_not_allowed")


async def test_a_cash_order_is_confirmed_at_once_and_texted(
    customer: Customer,
    sessions: SessionFactory,
    worker: Worker,
    phone: Phone,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(notification_tasks, "create_sms_sender", lambda _settings: phone)
    await customer.fill_cart(sona_masoori_rice_5kg=1)

    order = (await customer.place_order(pay_all_online=False)).json()

    assert order["status"] == "confirmed"
    assert order["address"]["village_en"] == "Repalle"
    assert (await customer.get("/cart")).json()["lines"] == []
    assert await reserved(sessions, "sona-masoori-rice-5kg") == 1
    assert await worker.run_queued_jobs() == ["notifications.send"]
    [(mobile, text)] = phone.messages
    assert mobile == "+919876543210"
    assert order["order_number"] in text
    assert "Rs 340" in text


async def test_an_online_order_is_confirmed_only_by_the_webhook(
    customer: Customer, worker: Worker
) -> None:
    await customer.fill_cart(toor_dal_1kg=2, tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=False)).json()
    assert order["status"] == "pending_payment"

    started = (await customer.start_payment(order["id"])).json()
    assert started["amount_paise"] == order["online_payable_paise"] == 3000
    assert (await customer.pay(order["id"])).status_code == 204
    assert await status_of(customer, order["id"]) == "pending_payment"

    await worker.run_queued_jobs()

    assert await status_of(customer, order["id"]) == "confirmed"


async def test_a_failed_payment_can_be_tried_again(customer: Customer, worker: Worker) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()

    await customer.pay(order["id"], "failed")
    await worker.run_queued_jobs()
    assert await status_of(customer, order["id"]) == "pending_payment"

    await customer.pay(order["id"])
    await worker.run_queued_jobs()
    assert await status_of(customer, order["id"]) == "confirmed"


async def test_starting_a_payment_twice_never_makes_two_to_pay(customer: Customer) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()

    started = [(await customer.start_payment(order["id"])).json() for _ in range(2)]

    assert started[0]["razorpay_order_id"] == started[1]["razorpay_order_id"]


async def webhook(
    customer: Customer, worker: Worker, razorpay_order_id: str, amount: int, event_id: str
) -> int:
    from divimart.integrations.razorpay import SimulatedRazorpay

    gateway = SimulatedRazorpay(worker.settings.razorpay_webhook_secret.get_secret_value())
    body, signature, _ = gateway.payment_webhook(
        razorpay_order_id=razorpay_order_id, amount_paise=amount, outcome="captured"
    )
    headers = {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event_id}
    response = await customer.http.post("/webhooks/razorpay", content=body, headers=headers)
    return response.status_code


async def test_a_repeated_webhook_is_processed_once(customer: Customer, worker: Worker) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()
    started = (await customer.start_payment(order["id"])).json()
    event = (started["razorpay_order_id"], started["amount_paise"], "evt_1")

    statuses = [await webhook(customer, worker, *event) for _ in range(2)]

    assert statuses == [204, 204]
    assert await worker.run_queued_jobs() == ["payments.process_webhook"]
    assert await status_of(customer, order["id"]) == "confirmed"


async def test_a_webhook_for_the_wrong_amount_does_not_confirm(
    customer: Customer, worker: Worker
) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()
    started = (await customer.start_payment(order["id"])).json()

    await webhook(customer, worker, started["razorpay_order_id"], 100, "evt_1")
    await worker.run_queued_jobs()

    assert await status_of(customer, order["id"]) == "pending_payment"


async def test_an_unsigned_webhook_is_refused(customer: Customer, sessions: SessionFactory) -> None:
    response = await customer.http.post(
        "/webhooks/razorpay",
        content=b'{"event": "payment.captured"}',
        headers={"X-Razorpay-Signature": "forged", "X-Razorpay-Event-Id": "evt_1"},
    )

    assert (response.status_code, response.json()["code"]) == (400, "webhook_rejected")
    assert await execute(sessions, "SELECT 1 FROM webhook_event") == []


async def test_a_double_tap_places_one_order(customer: Customer) -> None:
    await customer.fill_cart(toor_dal_1kg=2)
    key = uuid4()

    taps = await asyncio.gather(
        *(customer.place_order(pay_all_online=False, key=key) for _ in range(3))
    )

    assert {r.status_code for r in taps} == {201}
    assert len({r.json()["id"] for r in taps}) == 1
    assert len((await customer.get("/orders")).json()["items"]) == 1


async def test_two_customers_cannot_both_buy_the_last_one(
    customer: Customer, client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    other = await sign_up(client, phone, "9123456789")
    await other.add_address()
    await execute(sessions, "UPDATE product_variant SET stock_qty = 1 WHERE sku = 'toor-dal-1kg'")
    for buyer in (customer, other):
        await buyer.fill_cart(toor_dal_1kg=1)

    results = await asyncio.gather(
        *(buyer.place_order(pay_all_online=False) for buyer in (customer, other))
    )

    assert sorted(r.status_code for r in results) == [201, 409]
    [refused] = [r for r in results if r.status_code == 409]
    assert refused.json()["code"] == "out_of_stock"
    assert "Toor Dal (1 kg)" in refused.json()["title"]


async def test_an_unpaid_order_expires_and_gives_its_stock_back(
    customer: Customer, sessions: SessionFactory, worker: Worker
) -> None:
    await customer.fill_cart(tomato_1kg=3)
    order = (await customer.place_order(pay_all_online=True)).json()
    assert await reserved(sessions, "tomato-1kg") == 3
    await execute(sessions, "UPDATE customer_order SET payment_expires_at = now()")

    await order_tasks.expire_unpaid_orders.func(worker.context, 0)

    assert await status_of(customer, order["id"]) == "payment_expired"
    assert await reserved(sessions, "tomato-1kg") == 0
    assert (await customer.start_payment(order["id"])).json()["code"] == "payment_closed"


async def test_an_order_after_the_cutoff_is_refused_before_the_job_has_run(
    customer: Customer, sessions: SessionFactory
) -> None:
    await customer.fill_cart(toor_dal_1kg=2)
    await move_cutoff(sessions, utc_now() - timedelta(seconds=1))

    response = await customer.place_order(pay_all_online=False)

    assert (response.status_code, response.json()["code"]) == (409, "slot_closed")


async def test_the_cutoff_closes_once_locks_orders_and_opens_the_next_week(
    customer: Customer, sessions: SessionFactory, worker: Worker
) -> None:
    await customer.fill_cart(toor_dal_1kg=2)
    order = (await customer.place_order(pay_all_online=False)).json()
    await execute(
        sessions,
        "UPDATE delivery_slot SET cutoff_at = now(), week_start = week_start - 7, "
        "delivery_date = delivery_date - 7",
    )

    await asyncio.gather(*(order_tasks.close_due_slots.func(worker.context, 0) for _ in range(2)))

    assert await status_of(customer, order["id"]) == "locked"
    slots = await execute(sessions, "SELECT status, count(*) FROM delivery_slot GROUP BY status")
    assert dict(slots) == {"closed": 1, "open": 1}


async def test_a_payment_that_lands_after_the_cutoff_keeps_its_delivery(
    customer: Customer, sessions: SessionFactory, worker: Worker
) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()
    await customer.pay(order["id"])
    await execute(
        sessions,
        "UPDATE delivery_slot SET cutoff_at = now(), week_start = week_start - 7, "
        "delivery_date = delivery_date - 7",
    )
    await order_tasks.close_due_slots.func(worker.context, 0)

    await worker.run_queued_jobs()

    assert await status_of(customer, order["id"]) == "locked"


async def test_customers_cannot_see_or_use_each_others_things(
    customer: Customer, client: AsyncClient, phone: Phone
) -> None:
    await customer.fill_cart(tomato_1kg=1)
    order = (await customer.place_order(pay_all_online=True)).json()
    started = (await customer.start_payment(order["id"])).json()
    stranger = await sign_up(client, phone, "9123456789")
    await stranger.fill_cart(toor_dal_1kg=2)
    stranger.address_id = customer.address_id

    simulate = {"razorpay_order_id": started["razorpay_order_id"], "outcome": "captured"}
    attempts = [
        await stranger.get(f"/orders/{order['id']}"),
        await stranger.start_payment(order["id"]),
        await stranger.post("/dev/payments/simulate", simulate),
        await stranger.place_order(pay_all_online=False),
    ]

    assert [a.status_code for a in attempts] == [404] * 4
    assert (await stranger.get("/orders")).json()["items"] == []


async def test_order_history_is_newest_first_and_pages(customer: Customer) -> None:
    placed = []
    for _ in range(3):
        await customer.fill_cart(toor_dal_1kg=2)
        placed.append((await customer.place_order(pay_all_online=False)).json()["id"])

    first = (await customer.get("/orders?limit=2")).json()
    second = (await customer.get(f"/orders?limit=2&cursor={first['next_cursor']}")).json()

    assert [o["id"] for o in first["items"] + second["items"]] == placed[::-1]
    assert second["next_cursor"] is None
