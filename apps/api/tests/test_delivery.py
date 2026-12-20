"""The rider's round, the door, the proof, and the cash that comes back."""

import asyncio
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from tests.shop import Customer, Phone, sign_up, sign_up_as
from tests.van import NOW, Order, Van, detail, item_id, photo


async def test_a_round_leaves_only_packed_and_with_a_rider(
    customer: Customer, van: Van, phone: Phone
) -> None:
    """TC-DLV-19"""
    order_id = await customer.order(toor_dal_1kg=1)
    await van.close_orders()
    [batch] = await van.build()
    path = f"/admin/batches/{batch['id']}"

    async def leave() -> str:
        response = await van.admin.post(f"{path}/dispatch")
        return "" if response.status_code == 204 else str(response.json()["code"])

    assert await leave() == "rider_needed"
    stranger = {"rider_id": await customer.user_id()}
    assert (await van.admin.patch(path, stranger)).status_code == 404
    await van.admin.patch(path, {"rider_id": van.rider_id})
    assert await leave() == "orders_not_packed"
    await van.pack()
    phone.messages.clear()
    assert await leave() == ""
    assert await leave() == "invalid_transition"
    await van.worker.run_until_idle()

    assert (await customer.get(f"/orders/{order_id}")).json()["status"] == "out_for_delivery"
    [(_, text)] = [m for m in phone.messages if "on its way" in m[1]]
    assert "9000000001" in text.replace(" ", "")
    assert "Rs 176" in text


async def test_a_rider_sees_only_their_own_round(
    customer: Customer, van: Van, client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    """TC-DLV-04, TC-DLV-05"""
    order_id = await customer.order(toor_dal_1kg=1)
    other = await sign_up_as(Role.DELIVERY, client, phone, sessions, "9000000002")
    assert (await van.rider.get("/rider/batches/current")).json() is None
    await van.leave()
    [batch] = await van.batches()

    mine = (await van.rider.get("/rider/batches/current")).json()

    assert [stop["order_id"] for stop in mine["stops"]] == [order_id]
    assert mine["stops"][0]["recipient_mobile"] == "+919876543210"
    assert mine["cod_due_paise"] == 17600
    assert (await other.get("/rider/batches/current")).json() is None
    assert (await other.get(f"/rider/batches/{batch['id']}")).status_code == 403
    assert (await van.rider.get(f"/rider/batches/{batch['id']}")).status_code == 200
    stolen = await van.record(order_id, await van.outcome(), by=other)
    assert stolen.status_code == 403


async def test_a_delivery_with_its_cash_is_recorded_once(
    customer: Customer, van: Van, phone: Phone
) -> None:
    """TC-DLV-06, TC-DLV-13"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    body = await van.outcome(cod_collected_paise=32000, cod_mode="cash")
    await van.worker.run_until_idle()
    phone.messages.clear()
    key = uuid4()

    sent = [await van.record(order_id, body, key=key) for _ in range(2)]
    await van.worker.run_until_idle()

    assert [(r.status_code, r.json()["order_status"]) for r in sent] == [(200, "delivered")] * 2
    assert (await detail(van, order_id))["payments"][0]["status"] == "cod_collected"
    [batch] = await van.batches()
    assert (batch["cash_collected_paise"], batch["conflict_count"]) == (32000, 0)
    assert ["Collected: Rs 320" in text for _, text in phone.messages] == [True]


async def test_rejected_items_are_refunded_or_not_collected(van: Van, paid_order: Order) -> None:
    """TC-DLV-08"""
    order_id = await paid_order(toor_dal_1kg=2, tomato_1kg=2)
    await van.leave()
    tomato = await item_id(van, order_id, "Tomato")
    dal = await item_id(van, order_id, "Toor Dal")
    rejected = [{"item_id": tomato, "rejected_qty": 1}, {"item_id": dal, "rejected_qty": 1}]

    response = await van.record(
        order_id, await van.outcome(rejected=rejected, cod_collected_paise=16000, cod_mode="upi")
    )
    await van.worker.run_until_idle()

    assert response.json()["order_status"] == "partially_delivered"
    found = await detail(van, order_id)
    assert [(r["amount_paise"], r["reason"]) for r in found["refunds"]] == [
        (3000, "door_rejection")
    ]
    assert {i["name_en"]: i["final_qty"] for i in found["order"]["items"]} == {
        "Toor Dal": 1,
        "Tomato": 1,
    }
    [batch] = await van.batches()
    assert (batch["cod_due_paise"], batch["upi_collected_paise"]) == (16000, 16000)


async def test_a_failed_delivery_refunds_everything_and_flags_nobody(
    customer: Customer, van: Van, paid_order: Order
) -> None:
    """TC-DLV-09, TC-DLV-10, TC-COD-13"""
    order_id = await paid_order(toor_dal_1kg=1, tomato_1kg=1)
    await van.leave()
    taken = await van.upload("delivery_photo", photo(3))
    body = {
        "result": "failed",
        "failure_reason": "Not home",
        "photo_id": taken.json()["id"],
        "recorded_at": NOW,
    }

    assert (await van.record(order_id, body)).json()["order_status"] == "failed"

    found = await detail(van, order_id)
    assert [(r["amount_paise"], r["reason"]) for r in found["refunds"]] == [
        (4900, "failed_delivery")
    ]
    assert [p["status"] for p in found["payments"]] == ["captured", "cod_failed"]
    page = (await van.admin.get(f"/admin/customers/{await customer.user_id()}")).json()
    assert [order["id"] for order in page["cod_failures"]] == [order_id]
    assert page["is_cod_defaulter"] is False


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"signature_id": None}, "signature_required"),
        ({"signer_name": None}, "signature_required"),
        ({"photo_id": None}, "photo_required"),
        ({"cod_collected_paise": 32001, "cod_mode": "cash"}, "too_much_collected"),
        ({"cod_collected_paise": 31000, "cod_mode": "cash"}, "short_reason_required"),
        ({"cod_collected_paise": 32000}, "validation_failed"),
        ({"result": "failed"}, "validation_failed"),
    ],
)
async def test_an_incomplete_outcome_changes_nothing(
    customer: Customer, van: Van, changes: dict[str, Any], code: str
) -> None:
    """TC-DLV-11, TC-DLV-22, TC-DLV-23, TC-DLV-31"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()

    response = await van.record(order_id, await van.outcome(**changes))

    assert (response.status_code, response.json()["code"]) == (422, code)
    found = await detail(van, order_id)
    assert (found["order"]["status"], found["order"]["cod_due_paise"]) == (
        "out_for_delivery",
        32000,
    )


async def test_taking_back_everything_must_be_a_failed_delivery(
    customer: Customer, van: Van
) -> None:
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    dal = await item_id(van, order_id, "Toor Dal")

    body = await van.outcome(rejected=[{"item_id": dal, "rejected_qty": 2}])

    assert (await van.record(order_id, body)).json()["code"] == "nothing_accepted"


async def test_less_cash_needs_a_reason_and_shows_as_a_variance(
    customer: Customer, van: Van
) -> None:
    """TC-DLV-11, TC-DLV-17"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    body = await van.outcome(
        cod_collected_paise=31800, cod_mode="cash", cod_short_reason="No change"
    )
    assert (await van.record(order_id, body)).status_code == 200
    [batch] = await van.batches()
    path = f"/admin/batches/{batch['id']}/reconciliation"
    money = {"cash_received_paise": 31800, "upi_received_paise": 0}

    without = await van.admin.post(path, money)
    noted = await van.admin.post(path, money | {"note": "Rs 2 short, accepted"})

    assert without.json()["code"] == "note_required"
    assert noted.json()["variance_paise"] == -200


async def test_the_week_is_complete_when_every_round_is_counted(
    customer: Customer, van: Van, client: AsyncClient, phone: Phone
) -> None:
    """TC-DLV-15, TC-DLV-16, TC-DLV-18"""
    other = await sign_up(client, phone, "9123456789")
    await other.add_address("521121")
    orders = [await customer.order(toor_dal_1kg=2), await other.order(toor_dal_1kg=2)]
    await van.leave()
    batches = await van.batches()
    money = {"cash_received_paise": 32000, "upi_received_paise": 0}
    paths = [f"/admin/batches/{batch['id']}/reconciliation" for batch in batches]

    assert (await van.admin.post(paths[0], money)).json()["code"] == "stops_left"
    for order_id in orders:
        body = await van.outcome(cod_collected_paise=32000, cod_mode="cash")
        assert (await van.record(order_id, body)).status_code == 200
    assert (await van.admin.post(paths[0], money)).json()["variance_paise"] == 0
    assert (await van.status())["slot_status"] == "dispatched"
    assert (await van.admin.post(paths[1], money)).status_code == 201
    assert (await van.status())["slot_status"] == "completed"
    assert (await van.admin.post(paths[1], money)).status_code == 409
    late = await van.record(orders[0], await van.outcome())
    assert late.json()["code"] == "round_reconciled"


async def test_a_second_different_outcome_is_refused_and_shown_to_the_admin(
    customer: Customer, van: Van
) -> None:
    """TC-DLV-14"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    stop = await van.stop_of(order_id)
    paper = {"result": "failed", "failure_reason": "Not home", "recorded_at": NOW}
    assert (await van.admin.post(f"/admin/stops/{stop['id']}/outcome", paper)).status_code == 200

    late = await van.record(order_id, await van.outcome(cod_collected_paise=32000, cod_mode="cash"))

    assert late.json()["code"] == "already_recorded"
    [batch] = await van.batches()
    assert (batch["conflict_count"], batch["cash_collected_paise"]) == (1, 0)


async def test_two_outcomes_at_once_record_one(customer: Customer, van: Van) -> None:
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    bodies = [await van.outcome(cod_collected_paise=32000, cod_mode="cash") for _ in range(2)]

    results = await asyncio.gather(*(van.record(order_id, body) for body in bodies))

    assert sorted(r.status_code for r in results) == [200, 409]


async def test_an_admin_records_a_signed_paper_sheet(customer: Customer, van: Van) -> None:
    """TC-DLV-03, TC-DLV-28"""
    order_id = await customer.order(toor_dal_1kg=2)
    await van.leave()
    stop = await van.stop_of(order_id)
    path = f"/admin/stops/{stop['id']}/outcome"
    body = {
        "result": "delivered",
        "signer_name": "Lakshmi",
        "cod_collected_paise": 32000,
        "cod_mode": "cash",
        "recorded_at": NOW,
    }

    unsigned = await van.admin.post(path, body)
    signed = await van.admin.post(path, body | {"has_paper_signature": True})

    assert unsigned.json()["code"] == "signature_required"
    assert signed.json()["order_status"] == "delivered"


async def test_an_earlier_goodwill_refund_does_not_stop_the_delivery(
    van: Van, paid_order: Order
) -> None:
    order_id = await paid_order(toor_dal_1kg=2, tomato_1kg=2)
    goodwill = {"order_id": order_id, "amount_paise": 4000, "note": "Sorry"}
    await van.admin.post("/admin/refunds", goodwill)
    await van.leave()
    tomato = await item_id(van, order_id, "Tomato")
    body = await van.outcome(
        rejected=[{"item_id": tomato, "rejected_qty": 2}],
        cod_collected_paise=32000,
        cod_mode="cash",
    )

    assert (await van.record(order_id, body)).json()["order_status"] == "partially_delivered"
    assert [r["amount_paise"] for r in (await detail(van, order_id))["refunds"]] == [4000, 2000]
