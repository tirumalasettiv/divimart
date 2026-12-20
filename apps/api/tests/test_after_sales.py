"""Complaints, the weekly report, phone orders, ordering again, and leaving."""

import csv
from datetime import timedelta
from io import StringIO
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI

from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from divimart.core.time import utc_now
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.complaints import service as complaints
from divimart.modules.delivery import service as delivery
from tests.shop import MOBILE, PASSWORD, Customer, Phone, PictureShelf, execute, sign_up
from tests.test_access_rules import api_routes
from tests.van import Order, Van, detail, item_id, photo


async def deliver(van: Van, order_id: str, cash: int = 0, **changes: Any) -> None:
    await van.leave()
    paid = {"cod_collected_paise": cash, "cod_mode": "cash"} if cash else {}
    response = await van.record(order_id, await van.outcome(**paid, **changes))
    assert response.status_code == 200, response.text


async def complain(
    customer: Customer, order_item_id: str, *, reason: str = "spoiled"
) -> tuple[int, dict[str, Any]]:
    photo_id = str(uuid4())
    await customer.http.put(
        f"/media/uploads/{photo_id}?kind=complaint_photo",
        content=photo(),
        headers=customer.headers,
    )
    body = {"order_item_id": order_item_id, "reason": reason, "photo_id": photo_id}
    response = await customer.post("/complaints", body)
    return response.status_code, response.json()


async def resolve(admin: Customer, complaint_id: str, **body: Any) -> tuple[int, dict[str, Any]]:
    response = await admin.post(
        f"/admin/complaints/{complaint_id}/resolve", {"answer": "Sorry"} | body
    )
    return response.status_code, response.json()


async def test_a_complaint_about_a_prepaid_item_is_refunded_online(
    customer: Customer, van: Van, paid_order: Order, phone: Phone
) -> None:
    """P2-CMP-01"""
    order_id = await paid_order(toor_dal_1kg=1, tomato_1kg=2)
    await deliver(van, order_id, cash=16000)
    tomato = await item_id(van, order_id, "Tomato")

    status, made = await complain(customer, tomato)
    assert (status, made["status"]) == (201, "open")
    assert (await complain(customer, tomato))[1]["code"] == "already_reported"
    [listed] = (await van.admin.get("/admin/complaints")).json()["items"]
    assert (listed["line_total_paise"], listed["is_prepaid"]) == (6000, True)
    link = await van.admin.post(f"/admin/complaints/{made['id']}/view-photo")
    assert link.json()["url"].endswith("expires=300")

    refund = {"decision": "refund", "refund_paise": 6001}
    assert (await resolve(van.admin, made["id"], **refund))[1]["code"] == "refund_above_item"
    refund["refund_paise"] = 3000
    assert (await resolve(van.admin, made["id"], **refund))[0] == 200
    assert (await resolve(van.admin, made["id"], **refund))[0] == 409
    await van.worker.run_until_idle()

    found = await detail(van, order_id)
    assert [(r["amount_paise"], r["reason"], r["status"]) for r in found["refunds"]] == [
        (3000, "complaint", "processed")
    ]
    [mine] = (await customer.get(f"/orders/{order_id}/complaints")).json()
    assert (mine["status"], mine["refund_paise"], mine["answer"]) == ("refunded", 3000, "Sorry")
    assert any("We have answered" in text for _, text in phone.messages)


async def test_a_cash_item_is_paid_back_by_hand_or_replaced_next_week(
    customer: Customer, van: Van
) -> None:
    order_id = await customer.order(toor_dal_1kg=1, moong_dal_1kg=1)
    await deliver(
        van, order_id, cash=(await customer.get(f"/orders/{order_id}")).json()["cod_due_paise"]
    )
    dal = (await complain(customer, await item_id(van, order_id, "Toor Dal")))[1]
    moong = (await complain(customer, await item_id(van, order_id, "Moong Dal")))[1]

    by_hand = (await resolve(van.admin, dal["id"], decision="refund", refund_paise=16000))[1]
    replaced = (await resolve(van.admin, moong["id"], decision="replace"))[1]

    assert by_hand["complaint"]["status"] == "cash_refunded"
    assert (await detail(van, order_id))["refunds"] == []
    current = (await van.admin.get("/admin/slots/current/summary")).json()
    assert replaced["complaint"]["replacement_date"] == current["delivery_date"]
    slips = (await van.admin.get(f"/admin/slots/{current['slot_id']}/packing-slips")).json()
    assert [r["complaint"]["name_en"] for r in slips["replacements"]] == ["Moong Dal"]


async def test_a_complaint_must_come_within_a_day_and_from_the_buyer(
    customer: Customer, van: Van, sessions: SessionFactory, admin: Customer, phone: Phone
) -> None:
    order_id = await customer.order(toor_dal_1kg=1)
    dal = await item_id(van, order_id, "Toor Dal")
    assert (await complain(customer, dal))[0] == 404
    await deliver(van, order_id, cash=17600)
    stranger = await sign_up(customer.http, phone, "9123456789")
    assert (await complain(stranger, dal))[0] == 404
    assert (await stranger.get(f"/orders/{order_id}/complaints")).json() == []

    await execute(
        sessions,
        "UPDATE order_event SET created_at = now() - interval '24 hours 1 minute' "
        "WHERE status = 'delivered'",
    )
    assert (await complain(customer, dal))[1]["code"] == "complaint_window_closed"


async def test_an_open_complaint_keeps_the_proof(
    customer: Customer, van: Van, sessions: SessionFactory, shelf: PictureShelf
) -> None:
    """TC-DLV-29"""
    order_id = await customer.order(toor_dal_1kg=1)
    await deliver(van, order_id, cash=17600)
    made = (await complain(customer, await item_id(van, order_id, "Toor Dal")))[1]

    async def clean() -> int:
        async with sessions() as session:
            count = await delivery.delete_old_proofs(
                session,
                shelf,
                utc_now() + timedelta(days=400),
                in_dispute=await complaints.orders_in_dispute(session),
            )
            await session.commit()
            return count

    assert await clean() == 0
    await resolve(van.admin, made["id"], decision="reject")
    assert await clean() == 1


async def test_the_weekly_report_agrees_with_the_money(
    customer: Customer, van: Van, paid_order: Order, phone: Phone
) -> None:
    """P3-REP-01, TC-ADM-12"""
    other = await sign_up(customer.http, phone, "9123456789")
    await other.add_address("521121")
    split = await paid_order(toor_dal_1kg=1, tomato_1kg=2)
    failed = await other.order(toor_dal_1kg=1)
    await van.leave()
    tomato = await item_id(van, split, "Tomato")
    door = await van.outcome(
        rejected=[{"item_id": tomato, "rejected_qty": 1}],
        cod_collected_paise=16000,
        cod_mode="cash",
    )
    assert (await van.record(split, door)).status_code == 200
    away = await van.outcome()
    away = {k: away[k] for k in ("photo_id", "recorded_at", "gps")} | {
        "result": "failed",
        "failure_reason": "Away",
    }
    assert (await van.record(failed, away)).status_code == 200
    await van.worker.run_until_idle()

    path = f"/admin/reports/weekly?slot_id={van.slot_id}"
    report = (await van.admin.get(path)).json()
    sheet = await van.admin.get(path.replace("weekly", "weekly.csv", 1))

    assert (report["order_count"], report["delivered_count"]) == (2, 1)
    assert (report["goods_paise"], report["fees_paise"]) == (19000, 2200)
    assert (report["online_paise"], report["cod_paise"]) == (5200, 16000)
    assert report["goods_paise"] + report["fees_paise"] == (
        report["online_paise"] + report["cod_paise"]
    )
    assert report["refunded_paise"] == 3000
    assert [
        (v["village_en"], v["sales_paise"], v["cod_failure_count"]) for v in report["villages"]
    ] == [
        ("Avanigadda", 0, 1),
        ("Repalle", 19000, 0),
    ]
    assert [(c["name_en"], c["sales_paise"]) for c in report["categories"]] == [
        ("Pulses", 16000),
        ("Vegetables", 3000),
    ]
    rows = list(csv.reader(StringIO(sheet.text.removeprefix("\ufeff"))))
    assert ["total", "collected at the door", "", "160.00"] in rows
    assert "attachment" in sheet.headers["content-disposition"]


async def test_the_audit_log_can_be_searched(customer: Customer, admin: Customer) -> None:
    """TC-AUD-07"""
    user_id = await customer.user_id()
    await admin.patch(
        f"/admin/customers/{user_id}", {"is_cod_defaulter": True, "reason": "Refused"}
    )
    today = utc_now().date()

    async def found(query: str) -> list[str]:
        page = (await admin.get(f"/admin/audit-log?{query}")).json()
        return [entry["action"] for entry in page["items"]]

    assert await found("action=customer") == ["customer.cod_defaulter_flagged"]
    assert await found(f"entity_id={user_id}") == ["customer.cod_defaulter_flagged"]
    assert await found(f"actor_id={uuid4()}") == []
    assert await found(f"action=customer&to_date={today - timedelta(days=2)}") == []
    assert await found(f"action=customer&from_date={today - timedelta(days=1)}") != []


async def phone_order(
    customer: Customer, admin: Customer, *, online: bool, **cart: int
) -> tuple[int, dict[str, Any]]:
    items = [
        {"variant_id": await customer.variant(sku.replace("_", "-")), "qty": qty}
        for sku, qty in cart.items()
    ]
    response = await admin.post(
        f"/admin/customers/{await customer.user_id()}/orders",
        {"items": items, "address_id": customer.address_id, "pay_all_online": online},
    )
    return response.status_code, response.json()


async def test_an_admin_orders_for_a_customer_who_called(
    customer: Customer, van: Van, phone: Phone, sessions: SessionFactory
) -> None:
    """TC-ADM-08, TC-COD-18. The customer's own cart is left alone."""
    await customer.fill_cart(moong_dal_1kg=1)

    status, order = await phone_order(
        customer, van.admin, online=False, toor_dal_1kg=2, tomato_1kg=1
    )
    await van.worker.run_until_idle()

    assert (status, order["status"]) == (201, "pending_payment")
    assert (order["online_payable_paise"], order["cod_payable_paise"]) == (3000, 32000)
    [(mobile, text)] = phone.messages
    assert mobile == f"+91{MOBILE}"
    assert f"http://localhost:3000/orders/{order['id']}" in text
    assert "Rs 30" in text
    await customer.pay(order["id"])
    await van.worker.run_until_idle()
    assert (await customer.get(f"/orders/{order['id']}")).json()["status"] == "confirmed"
    assert len((await customer.get("/cart")).json()["lines"]) == 1
    rows = await execute(
        sessions, "SELECT actor_role FROM audit_log WHERE action = 'order.placed_by_phone'"
    )
    assert [row[0] for row in rows] == ["admin"]


async def test_a_flagged_customer_cannot_get_cash_by_calling(customer: Customer, van: Van) -> None:
    """P1-ADM-06"""
    flag = {"is_cod_defaulter": True, "reason": "Refused"}
    await van.admin.patch(f"/admin/customers/{await customer.user_id()}", flag)

    assert (await phone_order(customer, van.admin, online=False, toor_dal_1kg=2))[1]["code"] == (
        "cod_not_allowed"
    )
    assert (await phone_order(customer, van.admin, online=True, toor_dal_1kg=2))[0] == 201


async def test_the_last_order_can_be_ordered_again_at_todays_prices(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    """P3-GRO-01"""
    assert (await customer.post("/cart/reorder-last")).status_code == 404
    order_id = await customer.order(toor_dal_1kg=2, moong_dal_1kg=1)
    due = (await customer.get(f"/orders/{order_id}")).json()["cod_due_paise"]
    await deliver(van, order_id, cash=due)
    await execute(sessions, "UPDATE product SET active = false WHERE slug = 'moong-dal'")
    await execute(
        sessions, "UPDATE product_variant SET price_paise = 15000 WHERE sku = 'toor-dal-1kg'"
    )

    cart = (await customer.post("/cart/reorder-last")).json()

    assert [(line["name_en"], line["qty"], line["unit_price_paise"]) for line in cart["lines"]] == [
        ("Toor Dal", 2, 15000)
    ]


async def test_addresses_can_be_chosen_and_deleted(customer: Customer) -> None:
    """P1-CUS-01"""
    first = customer.address_id
    await customer.add_address("521121")
    second = customer.address_id

    async def listed() -> list[tuple[str, bool]]:
        return [(a["id"], a["is_default"]) for a in (await customer.get("/me/addresses")).json()]

    assert await listed() == [(second, True), (first, False)]
    assert (await customer.post(f"/me/addresses/{first}/default")).status_code == 200
    assert await listed() == [(first, True), (second, False)]

    async def delete(address_id: str) -> int:
        return (
            await customer.http.delete(f"/me/addresses/{address_id}", headers=customer.headers)
        ).status_code

    assert await delete(first) == 204
    assert await listed() == [(second, True)]
    assert await delete(first) == 404


async def test_a_deleted_account_leaves_the_orders_but_not_the_person(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    """TC-SEC-11"""
    order_id = await customer.order(toor_dal_1kg=1)
    waiting = {"mobile": MOBILE, "pincode": "500001"}
    await customer.http.post("/zones/waitlist", json=waiting)

    async def leave(password: str) -> tuple[int, str]:
        response = await customer.post("/me/delete-account", {"password": password})
        return response.status_code, "" if response.status_code == 204 else response.json()["code"]

    assert await leave(PASSWORD) == (409, "orders_unfinished")
    await deliver(van, order_id, cash=17600)
    assert await leave("wrong-password") == (403, "wrong_password")
    assert await leave(PASSWORD) == (204, "")

    sessions_left = "SELECT 1 FROM refresh_token t JOIN app_user u ON u.id = t.user_id "
    sessions_left += "WHERE u.deleted_at IS NOT NULL AND t.revoked_at IS NULL"
    assert await execute(sessions, sessions_left) == []
    found = await detail(van, order_id)
    assert found["order"]["total_paise"] == 17600
    assert found["order"]["address"]["recipient_name"] == "-"
    for table in (
        "app_user",
        "address",
        "customer_order",
        "idempotency_key",
        "login_attempt",
        "otp_challenge",
        "service_waitlist",
    ):
        rows = await execute(sessions, f"SELECT t::text FROM {table} t")  # noqa: S608
        assert not any(MOBILE in row[0] or "Temple Street" in row[0] for row in rows), table
    login = {"mobile": MOBILE, "password": PASSWORD}
    assert (await customer.http.post("/auth/login", json=login)).status_code == 401


@pytest.mark.parametrize("is_forged", [False, True])
async def test_the_browsers_word_for_a_payment_changes_nothing(
    customer: Customer, van: Van, is_forged: bool
) -> None:
    """TC-PAY-07, TC-PAY-08"""
    from divimart.integrations.razorpay import sign

    order_id = await customer.order(tomato_1kg=1, pay_all_online=True)
    started = (await customer.start_payment(order_id)).json()["razorpay_order_id"]
    secret = van.worker.settings.razorpay_key_secret.get_secret_value()
    signature = sign(f"{started}|pay_1".encode(), "guess" if is_forged else secret)

    response = await customer.post(
        "/payments/razorpay/verify",
        {
            "razorpay_order_id": started,
            "razorpay_payment_id": "pay_1",
            "razorpay_signature": signature,
        },
    )

    assert response.status_code == (400 if is_forged else 204)
    assert (await customer.get(f"/orders/{order_id}")).json()["status"] == "pending_payment"


async def test_a_token_of_a_deleted_account_can_write_nothing(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    address_id = customer.address_id
    left = await customer.post("/me/delete-account", {"password": PASSWORD})
    assert left.status_code == 204

    attempts = [
        await customer.http.put("/cart", json={"items": []}, headers=customer.headers),
        await customer.post(f"/me/addresses/{address_id}/default"),
        await customer.post("/checkout/quote"),
        await customer.place_order(pay_all_online=False),
        await customer.post("/me/delete-account", {"password": PASSWORD}),
    ]

    assert [response.status_code for response in attempts] == [401] * len(attempts)
    assert await execute(sessions, "SELECT 1 FROM customer_order") == []


def test_every_customer_write_checks_the_account(app: FastAPI) -> None:
    """A new route that forgets the check fails here."""
    unchecked = {
        # Deleting checks for itself; the others change nothing of the customer's.
        "/me/delete-account",
        "/payments/razorpay/verify",
        "/dev/payments/simulate",
    }
    for route in api_routes(app.routes):
        rules = [d.call for d in route.dependant.dependencies]
        is_customers = any(Role.CUSTOMER in getattr(rule, "roles", ()) for rule in rules)
        if is_customers and not {"GET"} >= set(route.methods or ()):
            if route.path.removeprefix("/api/v1") in unchecked:
                continue
            assert ACTIVE_ACCOUNT.dependency in rules, route.path


async def test_an_open_complaint_comes_before_leaving_and_its_photo_goes_after(
    customer: Customer, van: Van, sessions: SessionFactory, shelf: PictureShelf
) -> None:
    order_id = await customer.order(toor_dal_1kg=1)
    await deliver(van, order_id, cash=17600)
    made = (await complain(customer, await item_id(van, order_id, "Toor Dal")))[1]
    leave = {"password": PASSWORD}

    refused = await customer.post("/me/delete-account", leave)
    await resolve(van.admin, made["id"], decision="reject")
    async with sessions() as session:
        assert not await complaints.delete_old_photo(session, shelf, utc_now())
    accepted = await customer.post("/me/delete-account", leave)
    count = len(shelf.files)
    async with sessions() as session:
        assert await complaints.delete_old_photo(session, shelf, utc_now())
        assert not await complaints.delete_old_photo(session, shelf, utc_now())
        await session.commit()

    assert refused.json()["code"] == "complaint_open"
    assert accepted.status_code == 204
    assert len(shelf.files) == count - 1
