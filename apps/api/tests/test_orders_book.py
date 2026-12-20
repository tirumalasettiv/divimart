"""The admin's orders book: finding an order, reading it, and revealing a phone number."""

from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from tests.shop import MOBILE, Customer, Phone, Worker, execute, sign_up

OTHER_MOBILE = "9123456789"
BOOK = "/admin/orders"


async def found(admin: Customer, query: str = "") -> list[str]:
    response = await admin.get(f"{BOOK}?{query}")
    assert response.status_code == 200, response.text
    return [row["id"] for row in response.json()["items"]]


async def test_the_book_filters_by_payment_state(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    """TC-ADM-03"""
    cash = await customer.order(toor_dal_1kg=2)
    split = await customer.order(toor_dal_1kg=2, tomato_1kg=1)
    await customer.pay(split)
    paid = await customer.order(pay_all_online=True, tomato_1kg=3)
    await customer.pay(paid)
    await worker.run_queued_jobs()
    unpaid = await customer.order(toor_dal_1kg=2, tomato_1kg=1)

    assert await found(admin) == [unpaid, paid, split, cash]
    assert await found(admin, "payment_state=cod_due") == [split, cash]
    assert await found(admin, "payment_state=paid") == [paid]
    assert await found(admin, "payment_state=unpaid") == [unpaid]


async def test_the_book_filters_by_village_and_delivery(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-ADM-03"""
    repalle = await customer.order(toor_dal_1kg=2)
    await customer.add_address("521121")
    avanigadda = await customer.order(toor_dal_1kg=2)
    choices = (await admin.get(f"{BOOK}/filters")).json()
    areas = {area["village_en"]: area["id"] for area in choices["areas"]}
    [slot] = choices["slots"]

    assert await found(admin, f"area_id={areas['Repalle']}") == [repalle]
    assert await found(admin, f"area_id={areas['Avanigadda']}") == [avanigadda]
    assert await found(admin, f"area_id={areas['Nagayalanka']}") == []
    assert await found(admin, f"slot_id={slot['id']}") == [avanigadda, repalle]
    assert await found(admin, f"slot_id={areas['Repalle']}") == []


async def test_an_order_is_found_by_the_digits_a_masked_number_shows(
    customer: Customer, admin: Customer, client: AsyncClient, phone: Phone
) -> None:
    """P1-ADM-02. The account's number and the recipient's number both count."""
    other = await sign_up(client, phone, OTHER_MOBILE)
    await other.add_address()
    mine = await customer.order(toor_dal_1kg=2)
    for_family = await other.order(toor_dal_1kg=2)

    assert await found(admin, f"mobile_last4={OTHER_MOBILE[-4:]}") == [for_family]
    assert await found(admin, f"mobile_last4={MOBILE[-4:]}") == [for_family, mine]
    assert await found(admin, "mobile_last4=0001") == []
    assert (await admin.get(f"{BOOK}?mobile_last4=12a4")).status_code == 422
    assert (await admin.get(f"{BOOK}?mobile_last4={MOBILE}")).status_code == 422


async def test_the_book_comes_in_pages(customer: Customer, admin: Customer) -> None:
    orders = [await customer.order(toor_dal_1kg=1) for _ in range(3)]

    first = (await admin.get(f"{BOOK}?limit=2")).json()
    second = (await admin.get(f"{BOOK}?limit=2&cursor={first['next_cursor']}")).json()

    assert [row["id"] for row in first["items"] + second["items"]] == orders[::-1]
    assert second["next_cursor"] is None


async def test_an_order_shows_its_payments_and_history_with_numbers_masked(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    order_id = await customer.order(toor_dal_1kg=2, tomato_1kg=1)
    await customer.pay(order_id)
    await worker.run_queued_jobs()

    book = await admin.get(BOOK)
    response = await admin.get(f"{BOOK}/{order_id}")

    detail = response.json()
    assert detail["order"]["id"] == order_id
    assert detail["payment_state"] == "cod_due"
    assert [event["status"] for event in detail["events"]] == ["pending_payment", "confirmed"]
    assert [(p["method"], p["status"], p["amount_paise"]) for p in detail["payments"]] == [
        ("razorpay", "captured", 3000),
        ("cod", "cod_pending", 32000),
    ]
    assert detail["customer_mobile_masked"] == f"******{MOBILE[-4:]}"
    assert detail["recipient_mobile_masked"] == f"******{MOBILE[-4:]}"
    assert MOBILE not in response.text
    assert MOBILE not in book.text


async def test_revealing_a_number_is_audited(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-ADM-10, TC-AUD-05"""
    order_id = await customer.order(toor_dal_1kg=2)

    revealed = await admin.post(f"{BOOK}/{order_id}/reveal-mobile")

    assert revealed.json() == {
        "customer_mobile": f"+91{MOBILE}",
        "recipient_mobile": f"+91{MOBILE}",
    }
    rows = await execute(
        sessions,
        "SELECT actor_role, entity, entity_id::text, before, after FROM audit_log "
        "WHERE action = 'order.mobile_revealed'",
    )
    assert [tuple(row) for row in rows] == [("admin", "customer_order", order_id, None, None)]


async def test_an_unknown_order_is_not_found(admin: Customer) -> None:
    missing = "019b0000-0000-7000-8000-000000000000"
    assert (await admin.get(f"{BOOK}/{missing}")).status_code == 404
    assert (await admin.post(f"{BOOK}/{missing}/reveal-mobile")).status_code == 404
