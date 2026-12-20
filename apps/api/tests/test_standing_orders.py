"""P3-GRO-01, FR-18. A basket that is ordered by itself every week."""

from datetime import timedelta
from typing import Any

import pytest
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.time import INDIA, format_day, utc_now
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.orders import tasks as order_tasks
from divimart.modules.standing_orders import service, tasks
from tests.shop import PASSWORD, Customer, Phone, Worker, execute, move_cutoff, sign_up


@pytest.fixture(autouse=True)
def texts(phone: Phone, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(notification_tasks, "create_sms_sender", lambda _settings: phone)


async def save(customer: Customer, *, pay_all_online: bool = False, **basket: int) -> Any:
    items = [
        {"variant_id": await customer.variant(sku.replace("_", "-")), "qty": qty}
        for sku, qty in basket.items()
    ]
    return await customer.put(
        "/standing-order",
        {"items": items, "address_id": customer.address_id, "pay_all_online": pay_all_online},
    )


async def tick(worker: Worker, hours_left: float) -> None:
    """The worker's round, this long before orders close."""
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=hours_left))
    await tasks.remind_of_standing_orders(worker.context, 0)
    await tasks.place_standing_orders(worker.context, 0)
    await worker.run_until_idle()


async def orders(customer: Customer) -> list[dict[str, Any]]:
    return list((await customer.get("/orders")).json()["items"])


async def week(customer: Customer) -> str:
    return str((await customer.get("/standing-order")).json()["week"])


async def test_a_cash_basket_is_ordered_once_a_day_before_the_cutoff(
    customer: Customer, worker: Worker, phone: Phone
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=72))
    assert (await save(customer, toor_dal_1kg=2)).json()["week"] == "planned"

    await tick(worker, 49)
    assert (await orders(customer), phone.messages) == ([], [])
    await tick(worker, 47)
    await tick(worker, 46)
    assert await orders(customer) == []
    [(_, reminder)] = phone.messages
    assert "about Rs 320" in reminder
    assert "/weekly-order" in reminder
    await tick(worker, 23)
    await tick(worker, 22)

    [order] = await orders(customer)
    assert (order["status"], order["cod_due_paise"], order["can_cancel"]) == (
        "confirmed",
        32000,
        True,
    )
    assert await week(customer) == "placed"
    assert len(phone.messages) == 2


async def test_vegetables_wait_for_payment_until_the_cutoff(
    customer: Customer, worker: Worker, phone: Phone
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=1, tomato_1kg=1)

    await tick(worker, 10)

    [order] = await orders(customer)
    assert order["status"] == "pending_payment"
    assert order["payment_expires_at"] == order["cutoff_at"]
    assert (order["online_payable_paise"], order["cod_payable_paise"]) == (3000 + 1900, 16000)
    assert f"/orders/{order['id']}" in phone.messages[-1][1]
    await customer.pay(order["id"])
    await worker.run_until_idle()
    assert (await orders(customer))[0]["status"] == "confirmed"


async def test_the_next_week_is_ordered_again_at_the_new_price(
    customer: Customer, worker: Worker
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    await tick(worker, 10)
    await tick(worker, -1)
    await order_tasks.close_due_slots(worker.context, 0)
    await execute(
        worker.sessions,
        "UPDATE product_variant SET price_paise = 15000 WHERE sku = 'toor-dal-1kg'",
    )
    assert await week(customer) == "planned"

    await tick(worker, 10)

    assert [order["subtotal_paise"] for order in await orders(customer)] == [30000, 32000]


async def test_a_skipped_week_is_not_ordered(customer: Customer, worker: Worker) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)

    skipped = await customer.put("/standing-order/skip", {"is_skipped": True})
    await tick(worker, 10)
    late = await customer.put("/standing-order/skip", {"is_skipped": False})

    assert skipped.json()["week"] == "skipped"
    assert late.json()["code"] == "too_late_to_skip"
    assert await orders(customer) == []


async def test_a_week_already_ordered_is_not_ordered_again_when_the_cutoff_moves(
    customer: Customer, worker: Worker
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    await tick(worker, 10)
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))

    answers = [
        (await customer.put("/standing-order/skip", {"is_skipped": is_skipped})).json()["code"]
        for is_skipped in (True, False)
    ]
    await tick(worker, 10)

    assert answers == ["too_late_to_skip"] * 2
    assert len(await orders(customer)) == 1


async def test_the_reminder_names_the_day_even_for_a_basket_saved_just_before(
    customer: Customer, worker: Worker, phone: Phone
) -> None:
    await save(customer, toor_dal_1kg=2)

    await tick(worker, 25)

    places_on = format_day((utc_now() + timedelta(hours=1)).astimezone(INDIA).date(), "en")
    assert f"will be placed on {places_on}" in phone.messages[0][1]


async def test_a_skip_can_be_taken_back_in_time(customer: Customer, worker: Worker) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    await customer.put("/standing-order/skip", {"is_skipped": True})

    back = await customer.put("/standing-order/skip", {"is_skipped": False})
    await tick(worker, 10)

    assert back.json()["week"] == "planned"
    assert len(await orders(customer)) == 1


async def test_a_basket_saved_on_the_last_day_starts_next_week(
    customer: Customer, worker: Worker
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=5))

    saved = await save(customer, toor_dal_1kg=2)
    await tick(worker, 4)

    assert saved.json()["week"] == "skipped"
    assert await orders(customer) == []


async def test_what_is_sold_out_is_left_out_and_the_customer_is_told(
    customer: Customer, worker: Worker, phone: Phone, sessions: SessionFactory
) -> None:
    await move_cutoff(sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=3, moong_dal_1kg=1)
    await execute(sessions, "UPDATE product_variant SET stock_qty = 2 WHERE sku = 'toor-dal-1kg'")
    await execute(sessions, "UPDATE product_variant SET active = false WHERE sku = 'moong-dal-1kg'")

    await tick(worker, 10)

    [order] = await orders(customer)
    assert [(item["name_en"], item["ordered_qty"]) for item in order["items"]] == [("Toor Dal", 2)]
    assert any("left out" in text for _, text in phone.messages)


async def test_a_basket_with_nothing_left_is_not_ordered_and_the_customer_is_told_once(
    customer: Customer, worker: Worker, phone: Phone, sessions: SessionFactory
) -> None:
    await move_cutoff(sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=3)
    await execute(sessions, "UPDATE product_variant SET stock_qty = 0 WHERE sku = 'toor-dal-1kg'")

    await tick(worker, 10)
    await tick(worker, 9)

    assert await orders(customer) == []
    assert await week(customer) == "failed"
    assert ["could not place" in text for _, text in phone.messages] == [True]


async def test_a_customer_who_may_not_pay_cash_any_more_is_asked_to_pay_online(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    flag = {"is_cod_defaulter": True, "reason": "Refused"}
    await admin.patch(f"/admin/customers/{await customer.user_id()}", flag)

    await tick(worker, 10)

    [order] = await orders(customer)
    assert (order["status"], order["cod_payable_paise"]) == ("pending_payment", 0)


async def test_a_deleted_address_stops_the_order(
    customer: Customer, worker: Worker, phone: Phone
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    await customer.http.delete(f"/me/addresses/{customer.address_id}", headers=customer.headers)

    await tick(worker, 10)

    assert await week(customer) == "failed"
    assert "could not place" in phone.messages[-1][1]


async def test_the_basket_can_be_changed_and_stopped(customer: Customer) -> None:
    assert (await customer.get("/standing-order")).json() is None
    await save(customer, toor_dal_1kg=2)

    changed = (await save(customer, pay_all_online=True, moong_dal_1kg=1)).json()
    stopped = await customer.http.delete("/standing-order", headers=customer.headers)

    lines = changed["quote"]["cart"]["lines"]
    assert [(line["name_en"], line["qty"]) for line in lines] == [("Moong Dal", 1)]
    assert changed["pay_all_online"] is True
    assert stopped.status_code == 204
    assert (await customer.get("/standing-order")).json() is None


async def test_nobody_can_deliver_to_somebody_elses_address(customer: Customer) -> None:
    customer.address_id = "00000000-0000-0000-0000-000000000000"

    assert (await save(customer, toor_dal_1kg=2)).status_code == 404


async def test_a_deleted_account_orders_nothing(customer: Customer, worker: Worker) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)

    left = await customer.post("/me/delete-account", {"password": PASSWORD})
    await tick(worker, 10)

    assert left.status_code == 204
    counts = "SELECT (SELECT count(*) FROM standing_order), (SELECT count(*) FROM customer_order)"
    assert [tuple(row) for row in await execute(worker.sessions, counts)] == [(0, 0)]


async def test_cash_is_used_while_online_payment_is_off(customer: Customer, worker: Worker) -> None:
    """The screen then shows cash as the only way, so that is what must happen."""
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, pay_all_online=True, toor_dal_1kg=2)
    await execute(worker.sessions, "UPDATE app_setting SET is_online_checkout_on = false")

    await tick(worker, 10)

    [order] = await orders(customer)
    assert (order["status"], order["cod_due_paise"]) == ("confirmed", 32000)


async def test_closing_orders_early_tells_those_whose_week_is_lost(
    customer: Customer, admin: Customer, worker: Worker, phone: Phone
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    slot_id = (await admin.get("/admin/slots/current/summary")).json()["slot_id"]
    phone.messages.clear()

    await admin.post(f"/admin/slots/{slot_id}/close", {"reason": "Rain"})
    await worker.run_until_idle()

    assert ["closed early" in text for _, text in phone.messages] == [True]
    assert await week(customer) == "planned"


async def test_a_basket_is_never_ordered_a_week_early(customer: Customer, worker: Worker) -> None:
    """The delivery it was listed for may close before its turn comes."""
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=100))
    await save(customer, toor_dal_1kg=2)
    [(standing_id,)] = await execute(worker.sessions, "SELECT id FROM standing_order")

    async with worker.sessions() as session:
        await service.place(session, standing_id, utc_now())
        await service.remind(session, standing_id, utc_now())
        await session.commit()
    await worker.run_until_idle()

    assert await orders(customer) == []
    assert await week(customer) == "planned"


async def test_one_basket_in_trouble_does_not_stop_the_others(
    client: AsyncClient,
    customer: Customer,
    worker: Worker,
    phone: Phone,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await save(customer, toor_dal_1kg=2)
    other = await sign_up(client, phone, "9123456789")
    await other.add_address()
    await save(other, toor_dal_1kg=1)
    place, calls = service.place, 0

    async def first_one_breaks(*args: Any) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("broken")
        await place(*args)

    monkeypatch.setattr(service, "place", first_one_breaks)
    await tick(worker, 10)

    assert [len(await orders(who)) for who in (customer, other)] == [0, 1]


async def test_what_is_off_sale_for_a_while_stays_in_the_basket(
    customer: Customer, worker: Worker
) -> None:
    await save(customer, toor_dal_1kg=2, moong_dal_1kg=1)
    moong = await customer.variant("moong-dal-1kg")
    on_sale = "UPDATE product_variant SET active = :active WHERE sku = 'moong-dal-1kg'"
    await execute(worker.sessions, on_sale, active=False)

    shown = (await customer.get("/standing-order")).json()
    items = [{"variant_id": moong, "qty": 1}]
    items += [{"variant_id": await customer.variant("toor-dal-1kg"), "qty": 3}]
    body = {"items": items, "address_id": customer.address_id, "pay_all_online": False}
    saved = await customer.put("/standing-order", body)
    await execute(worker.sessions, on_sale, active=True)

    off_sale = [(item["name_en"], item["qty"]) for item in shown["off_sale"]]
    assert (off_sale, saved.status_code) == ([("Moong Dal", 1)], 200)
    after = (await customer.get("/standing-order")).json()
    lines = after["quote"]["cart"]["lines"]
    assert sorted((line["name_en"], line["qty"]) for line in lines) == [
        ("Moong Dal", 1),
        ("Toor Dal", 3),
    ]
    assert after["off_sale"] == []


async def test_a_customer_with_a_weekly_order_to_pay_is_not_told_to_order_the_same_cart(
    customer: Customer, worker: Worker, phone: Phone
) -> None:
    await move_cutoff(worker.sessions, utc_now() + timedelta(hours=40))
    await customer.fill_cart(tomato_1kg=1)
    await save(customer, tomato_1kg=1)
    await tick(worker, 23)
    assert (await orders(customer))[0]["status"] == "pending_payment"
    phone.messages.clear()

    await order_tasks.remind_to_order(worker.context, 0)
    await worker.run_until_idle()

    assert phone.messages == []
