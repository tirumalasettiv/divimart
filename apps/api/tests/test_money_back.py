"""Refunds, cancelling, late payments and the settings that change how money is taken."""

import asyncio
from datetime import timedelta
from typing import Literal

import pytest

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.integrations.razorpay import SimulatedRazorpay
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.orders import service as orders
from divimart.modules.orders import tasks as order_tasks
from tests.shop import Customer, Phone, Worker, execute, move_cutoff

SETTINGS = "/admin/settings"


@pytest.fixture(autouse=True)
def texts(phone: Phone, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    monkeypatch.setattr(notification_tasks, "create_sms_sender", lambda _settings: phone)
    return phone.messages


async def paid_order(
    customer: Customer, worker: Worker, *, pay_all_online: bool = False, **cart: int
) -> str:
    order_id = await customer.order(pay_all_online=pay_all_online, **cart)
    await customer.pay(order_id)
    await worker.run_until_idle()
    return order_id


async def refund(admin: Customer, order_id: str, amount: int, key: object = None) -> int:
    body = {"order_id": order_id, "amount_paise": amount, "note": "Sorry"}
    return (await admin.post("/admin/refunds", body, key=key)).status_code


async def refunds(admin: Customer, order_id: str) -> list[tuple[int, str, str]]:
    detail = (await admin.get(f"/admin/orders/{order_id}")).json()
    return [(r["amount_paise"], r["reason"], r["status"]) for r in detail["refunds"]]


async def reserved(sessions: SessionFactory) -> int:
    [(qty,)] = await execute(sessions, "SELECT sum(reserved_qty) FROM product_variant")
    return int(qty)


async def report_refund(
    customer: Customer, worker: Worker, refund_id: str, outcome: Literal["processed", "failed"]
) -> None:
    gateway = SimulatedRazorpay(worker.settings.razorpay_webhook_secret.get_secret_value())
    body, signature, event_id = gateway.refund_webhook(
        refund_id=refund_id, amount_paise=1, outcome=outcome
    )
    headers = {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event_id}
    await customer.http.post("/webhooks/razorpay", content=body, headers=headers)


async def test_cancelling_gives_back_the_money_and_the_stock(
    customer: Customer,
    admin: Customer,
    worker: Worker,
    sessions: SessionFactory,
    texts: list[tuple[str, str]],
) -> None:
    """TC-SLOT-12"""
    order_id = await paid_order(customer, worker, toor_dal_1kg=2, tomato_1kg=1)
    assert await reserved(sessions) == 3
    assert (await customer.get(f"/orders/{order_id}")).json()["can_cancel"] is True

    cancelled = (await customer.post(f"/orders/{order_id}/cancel")).json()
    await worker.run_until_idle()

    assert (cancelled["status"], cancelled["can_cancel"]) == ("cancelled", False)
    assert cancelled["refunded_paise"] == 3000
    assert await reserved(sessions) == 0
    assert await refunds(admin, order_id) == [(3000, "cancellation", "processed")]
    detail = (await admin.get(f"/admin/orders/{order_id}")).json()
    assert [p["status"] for p in detail["payments"]] == ["captured", "cod_voided"]
    sent = [text for _, text in texts]
    assert any("is cancelled. Refund: Rs 30." in text for text in sent)
    assert any("has refunded Rs 30" in text for text in sent)


async def test_a_second_cancel_changes_nothing(
    customer: Customer, sessions: SessionFactory
) -> None:
    order_id = await customer.order(toor_dal_1kg=2)

    taps = [
        await customer.post(
            f"/orders/{order_id}/cancel", key="0" * 8 + "-0000-4000-8000-" + "1" * 12
        )
        for _ in range(2)
    ]
    again = await customer.post(f"/orders/{order_id}/cancel")

    assert [tap.status_code for tap in taps] == [200, 200]
    assert again.status_code == 409
    assert await reserved(sessions) == 0


async def test_an_order_cannot_be_cancelled_after_the_cutoff(
    customer: Customer, sessions: SessionFactory, worker: Worker
) -> None:
    """TC-SLOT-11: refused at once, even before the closing job has run, and after it."""
    order_id = await customer.order(toor_dal_1kg=2)
    await move_cutoff(sessions, utc_now() - timedelta(seconds=1))
    before_the_job = await customer.post(f"/orders/{order_id}/cancel")
    await execute(sessions, "UPDATE delivery_slot SET week_start = week_start - 7")
    await order_tasks.close_due_slots.func(worker.context, 0)
    after_the_job = await customer.post(f"/orders/{order_id}/cancel")

    for response in (before_the_job, after_the_job):
        assert (response.status_code, response.json()["code"]) == (409, "slot_closed")
    assert (await customer.get(f"/orders/{order_id}")).json()["can_cancel"] is False


async def test_refunds_never_exceed_what_was_paid_online(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    """TC-PAY-21"""
    order_id = await paid_order(customer, worker, toor_dal_1kg=2, tomato_1kg=4)

    assert await refund(admin, order_id, 4000) == 201
    assert await refund(admin, order_id, 8001) == 409
    assert await refund(admin, order_id, 8000) == 201
    assert await refund(admin, order_id, 1) == 409


async def test_two_refunds_at_once_cannot_both_take_the_money(
    customer: Customer, admin: Customer, worker: Worker
) -> None:
    """TC-PAY-22"""
    order_id = await paid_order(customer, worker, pay_all_online=True, tomato_1kg=4)

    statuses = await asyncio.gather(*(refund(admin, order_id, 8000) for _ in range(2)))

    assert sorted(statuses) == [201, 409]


async def test_a_cash_order_has_nothing_to_refund(customer: Customer, admin: Customer) -> None:
    assert await refund(admin, await customer.order(toor_dal_1kg=2), 100) == 409


async def test_a_failed_refund_alerts_the_admin_and_can_be_retried(
    customer: Customer, admin: Customer, worker: Worker, texts: list[tuple[str, str]]
) -> None:
    """TC-PAY-23"""
    order_id = await paid_order(customer, worker, pay_all_online=True, tomato_1kg=4)
    texts.clear()
    body = {"order_id": order_id, "amount_paise": 3000, "note": "Sorry"}
    refund_id = (await admin.post("/admin/refunds", body)).json()["id"]
    await report_refund(customer, worker, refund_id, "failed")
    # The report came before the worker had sent the refund, so nothing is sent.
    await worker.run_until_idle()

    summary = (await admin.get("/admin/slots/current/summary")).json()
    assert summary["failed_refund_order_ids"] == [order_id]
    assert await refunds(admin, order_id) == [(3000, "goodwill", "failed")]
    assert texts == []

    assert (await admin.post(f"/admin/refunds/{refund_id}/retry")).status_code == 200
    assert (await admin.post(f"/admin/refunds/{refund_id}/retry")).status_code == 409
    await worker.run_until_idle()

    assert await refunds(admin, order_id) == [(3000, "goodwill", "processed")]
    assert len(texts) == 1


async def test_refunds_are_audited(
    customer: Customer, admin: Customer, worker: Worker, sessions: SessionFactory
) -> None:
    order_id = await paid_order(customer, worker, pay_all_online=True, tomato_1kg=1)
    await refund(admin, order_id, 1000)
    await refund(admin, order_id, 9999)
    await worker.run_until_idle()

    rows = await execute(
        sessions,
        "SELECT action, actor_role, (after->>'amount_paise')::int FROM audit_log "
        "WHERE entity = 'refund' ORDER BY id",
    )
    assert [tuple(row) for row in rows] == [
        ("payment.refund_requested", "admin", 1000),
        ("payment.refund_processed", None, 1000),
    ]


async def expire(sessions: SessionFactory, worker: Worker) -> None:
    await execute(sessions, "UPDATE customer_order SET payment_expires_at = now()")
    await order_tasks.expire_unpaid_orders.func(worker.context, 0)


async def test_money_that_arrives_just_too_late_still_places_the_order(
    customer: Customer, worker: Worker, sessions: SessionFactory
) -> None:
    """TC-PAY-15, with the stock still there."""
    order_id = await customer.order(toor_dal_1kg=1, tomato_1kg=2)
    await customer.pay(order_id)
    await expire(sessions, worker)

    await worker.run_until_idle()

    order = (await customer.get(f"/orders/{order_id}")).json()
    assert (order["status"], order["refunded_paise"]) == ("confirmed", 0)
    assert await reserved(sessions) == 3


async def test_money_that_arrives_after_the_stock_is_gone_is_sent_back(
    customer: Customer, admin: Customer, worker: Worker, sessions: SessionFactory
) -> None:
    """TC-PAY-15. Nothing stays reserved, not even the items that were still there."""
    order_id = await customer.order(toor_dal_1kg=1, tomato_1kg=2)
    await customer.pay(order_id)
    await expire(sessions, worker)
    await execute(sessions, "UPDATE product_variant SET stock_qty = 1 WHERE sku = 'tomato-1kg'")

    await worker.run_until_idle()

    order = (await customer.get(f"/orders/{order_id}")).json()
    assert order["status"] == "payment_expired"
    assert await refunds(admin, order_id) == [
        (order["online_payable_paise"], "late_payment", "processed")
    ]
    assert await reserved(sessions) == 0


async def change_settings(admin: Customer, **changes: object) -> None:
    current = (await admin.get(SETTINGS)).json()
    assert (await admin.put(SETTINGS, current | changes)).status_code == 200


async def test_with_online_checkout_off_only_cash_orders_go_through(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-PAY-24, TC-ADM-11"""
    waiting = await customer.order(tomato_1kg=1, pay_all_online=True)
    await change_settings(admin, is_online_checkout_on=False)

    await customer.fill_cart(toor_dal_1kg=2, tomato_1kg=1)
    mixed = (await customer.post("/checkout/quote")).json()["options"]
    refused = await customer.place_order(pay_all_online=True)
    await customer.fill_cart(toor_dal_1kg=2)
    staples = (await customer.post("/checkout/quote")).json()["options"]
    accepted = await customer.place_order(pay_all_online=False)

    assert (await customer.get("/shop/status")).json()["is_online_checkout_on"] is False
    assert mixed == []
    assert refused.json()["code"] == "online_checkout_off"
    assert [option["pay_all_online"] for option in staples] == [False]
    assert accepted.json()["status"] == "confirmed"
    assert (await customer.start_payment(waiting)).json()["code"] == "online_checkout_off"
    rows = await execute(
        sessions, "SELECT before, after FROM audit_log WHERE action = 'settings.changed'"
    )
    assert [tuple(row) for row in rows] == [
        ({"is_online_checkout_on": True}, {"is_online_checkout_on": False})
    ]


async def test_the_delivery_fee_follows_the_settings(customer: Customer, admin: Customer) -> None:
    """TC-ADM-11"""
    await change_settings(admin, delivery_fee_free_from_paise=50000, delivery_fee_percent=5)

    cart = (await customer.fill_cart(toor_dal_1kg=2)).json()

    assert cart["delivery_fee_paise"] == 1600
    assert cart["free_delivery_gap_paise"] == 18000


@pytest.mark.parametrize(
    "bad", [{"delivery_fee_percent": 101}, {"delivery_fee_free_from_paise": -1}]
)
async def test_impossible_settings_are_refused(admin: Customer, bad: dict[str, int]) -> None:
    current = (await admin.get(SETTINGS)).json()
    assert (await admin.put(SETTINGS, current | bad)).status_code == 422


async def test_closing_early_locks_orders_and_opens_the_following_week(
    customer: Customer, admin: Customer, sessions: SessionFactory
) -> None:
    """TC-SLOT-16"""
    order_id = await customer.order(toor_dal_1kg=2)
    slot = (await admin.get("/admin/slots/current/summary")).json()
    path = f"/admin/slots/{slot['slot_id']}/close"

    assert (await admin.post(path, {"reason": " "})).status_code == 422
    assert (await admin.post(path, {"reason": "Van broke down"})).status_code == 204
    assert (await admin.post(path, {"reason": "Again"})).status_code == 409

    following = (await admin.get("/admin/slots/current/summary")).json()
    assert following["delivery_date"] > slot["delivery_date"]
    order = (await customer.get(f"/orders/{order_id}")).json()
    assert (order["status"], order["is_slot_open"]) == ("locked", False)
    [row] = await execute(
        sessions, "SELECT actor_role, after FROM audit_log WHERE action = 'slot.closed'"
    )
    assert tuple(row) == ("admin", {"reason": "Van broke down"})


async def test_a_new_schedule_starts_with_the_next_delivery(
    customer: Customer, admin: Customer
) -> None:
    """TC-SLOT-14"""
    before = (await admin.get("/admin/slots/current/summary")).json()
    schedule = {
        "cutoff_weekday": 3,
        "cutoff_time": "17:00:00",
        "delivery_weekday": 6,
        "holidays": [],
    }

    assert (await admin.put("/admin/schedule", schedule)).json() == schedule
    unchanged = (await admin.get("/admin/slots/current/summary")).json()
    await admin.post(f"/admin/slots/{before['slot_id']}/close", {"reason": "Early"})
    after = (await customer.get("/slots/current")).json()

    assert unchanged["cutoff_at"] == before["cutoff_at"]
    assert after["cutoff_at"].endswith("T11:30:00Z")
    assert after["delivery_date"] > before["delivery_date"]
    backwards = schedule | {"cutoff_weekday": 5, "delivery_weekday": 2}
    assert (await admin.put("/admin/schedule", backwards)).status_code == 422


async def test_customers_with_a_waiting_cart_are_reminded_once(
    customer: Customer,
    sessions: SessionFactory,
    worker: Worker,
    texts: list[tuple[str, str]],
) -> None:
    """TC-SLOT-17"""
    await customer.fill_cart(toor_dal_1kg=1)

    async def remind(hours: int) -> None:
        await move_cutoff(sessions, utc_now() + timedelta(hours=hours))
        async with sessions() as session:
            await orders.remind_to_order(session, utc_now())
            await session.commit()
        await worker.run_until_idle()

    await remind(hours=48)
    assert texts == []
    await remind(hours=23)
    await remind(hours=22)
    assert len(texts) == 1

    await customer.place_order(pay_all_online=False)
    await worker.run_until_idle()
    await customer.fill_cart(toor_dal_1kg=1)
    await execute(sessions, "DELETE FROM notification")
    texts.clear()
    await remind(hours=21)
    assert texts == []


def test_every_text_exists_in_both_languages() -> None:
    from divimart.modules.notifications.service import TEMPLATES

    assert all(set(words) == {"en", "te"} for words in TEMPLATES.values())
