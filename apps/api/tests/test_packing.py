"""After the cutoff: what to pick, what was short, and who carries it."""

from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from tests.shop import Customer, Phone, execute, sign_up
from tests.van import Order, Van, detail, item_id


async def test_the_pick_list_adds_up_the_orders_and_is_final_only_after_the_cutoff(
    customer: Customer, van: Van, paid_order: Order
) -> None:
    """TC-ADM-04, TC-ADM-05"""
    await customer.order(toor_dal_1kg=2)
    await paid_order(toor_dal_1kg=1, tomato_1kg=2)
    await customer.order(tomato_1kg=9, pay_all_online=True)
    cancelled = await customer.order(toor_dal_1kg=5)
    await customer.post(f"/orders/{cancelled}/cancel")
    slot_id = (await van.admin.get("/admin/slots/current/summary")).json()["slot_id"]
    path = f"/admin/slots/{slot_id}/pick-list"

    early = (await van.admin.get(path)).json()
    await van.close_orders()
    final = (await van.admin.get(path)).json()

    assert (early["is_final"], final["is_final"]) == (False, True)
    assert [(line["name_en"], line["qty"]) for line in final["lines"]] == [
        ("Tomato", 2),
        ("Toor Dal", 3),
    ]


async def test_packing_slips_are_grouped_by_village_and_show_who_must_prepay(
    customer: Customer, van: Van, client: AsyncClient, phone: Phone
) -> None:
    """TC-ADM-06"""
    other = await sign_up(client, phone, "9123456789")
    await other.add_address("521121")
    first = await customer.order(toor_dal_1kg=2)
    second = await other.order(toor_dal_1kg=2)
    third = await customer.order(toor_dal_1kg=2)
    flag = {"is_cod_defaulter": True, "reason": "Refused"}
    await van.admin.patch(f"/admin/customers/{await other.user_id()}", flag)
    await van.close_orders()

    sheet = (await van.admin.get(f"/admin/slots/{van.slot_id}/packing-slips")).json()

    assert [(s["order"]["id"], s["is_cod_defaulter"]) for s in sheet["slips"]] == [
        (second, True),
        (first, False),
        (third, False),
    ]


async def test_a_short_prepaid_item_is_refunded_and_a_short_cash_item_is_not_collected(
    customer: Customer, van: Van, paid_order: Order, phone: Phone
) -> None:
    """TC-PAY-20, TC-COD-20"""
    order_id = await paid_order(toor_dal_1kg=2, tomato_1kg=3)
    await van.close_orders()
    tomato = await item_id(van, order_id, "Tomato")
    dal = await item_id(van, order_id, "Toor Dal")
    path = f"/admin/orders/{order_id}/short-items"
    phone.messages.clear()

    assert (
        await van.admin.post(
            path,
            {"items": [{"item_id": tomato, "packed_qty": 2}, {"item_id": dal, "packed_qty": 1}]},
        )
    ).status_code == 204
    again = await van.admin.post(path, {"items": [{"item_id": tomato, "packed_qty": 2}]})
    await van.worker.run_until_idle()

    found = await detail(van, order_id)
    assert again.json()["code"] == "not_fewer"
    assert [(r["amount_paise"], r["reason"], r["status"]) for r in found["refunds"]] == [
        (3000, "short_item", "processed")
    ]
    assert found["order"]["cod_due_paise"] == 16000
    assert any("Refund: Rs 30. Due on delivery now: Rs 160." in text for _, text in phone.messages)


async def test_an_order_with_nothing_left_is_cancelled_and_refunded_with_its_fee(
    van: Van, paid_order: Order
) -> None:
    order_id = await paid_order(tomato_1kg=2, pay_all_online=True)
    await van.close_orders()
    tomato = await item_id(van, order_id, "Tomato")

    await van.admin.post(
        f"/admin/orders/{order_id}/short-items", {"items": [{"item_id": tomato, "packed_qty": 0}]}
    )

    found = await detail(van, order_id)
    assert found["order"]["status"] == "cancelled"
    assert found["order"]["refunded_paise"] == 6600
    assert await van.build() == []


async def test_packing_takes_goods_off_the_shelf_once(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    stock = "SELECT stock_qty, reserved_qty FROM product_variant WHERE sku = 'toor-dal-1kg'"
    [(before, _)] = await execute(sessions, stock)
    order_id = await customer.order(toor_dal_1kg=3)
    await van.close_orders()
    dal = await item_id(van, order_id, "Toor Dal")
    await van.admin.post(
        f"/admin/orders/{order_id}/short-items", {"items": [{"item_id": dal, "packed_qty": 2}]}
    )

    assert (await van.admin.post(f"/admin/orders/{order_id}/pack")).status_code == 204
    assert (await van.admin.post(f"/admin/orders/{order_id}/pack")).status_code == 409

    assert [tuple(row) for row in await execute(sessions, stock)] == [(before - 3, 0)]


async def test_every_order_is_in_one_round_per_route_in_village_order(
    customer: Customer, van: Van, client: AsyncClient, phone: Phone
) -> None:
    """TC-DLV-01. Building again adds nothing twice."""
    other = await sign_up(client, phone, "9123456789")
    await other.add_address("521121")
    mine = [await customer.order(toor_dal_1kg=1) for _ in range(2)]
    theirs = await other.order(toor_dal_1kg=1)
    await van.close_orders()

    await van.build()
    batches = await van.build()

    assert [(b["route_code"], b["stop_count"]) for b in batches] == [("AVG", 1), ("RPL", 2)]
    assert (await van.status())["unassigned_count"] == 0
    assert [(await van.stop_of(order_id))["sequence"] for order_id in [*mine, theirs]] == [1, 2, 1]


async def test_an_order_paid_after_the_cutoff_joins_the_round(customer: Customer, van: Van) -> None:
    """TC-SLOT-09"""
    await customer.order(toor_dal_1kg=1)
    late = await customer.order(toor_dal_1kg=1, tomato_1kg=1)
    await customer.pay(late)
    await van.close_orders()
    assert [batch["stop_count"] for batch in await van.build()] == [1]
    await van.worker.run_until_idle()

    assert (await van.status())["unassigned_count"] == 1
    assert [batch["stop_count"] for batch in await van.build()] == [2]


async def test_an_earlier_goodwill_refund_does_not_stop_the_packing(
    van: Van, paid_order: Order
) -> None:
    order_id = await paid_order(toor_dal_1kg=2, tomato_1kg=2)
    goodwill = {"order_id": order_id, "amount_paise": 4000, "note": "Sorry"}
    await van.admin.post("/admin/refunds", goodwill)
    await van.close_orders()
    tomato = await item_id(van, order_id, "Tomato")

    short = {"items": [{"item_id": tomato, "packed_qty": 0}]}
    response = await van.admin.post(f"/admin/orders/{order_id}/short-items", short)

    assert response.status_code == 204
    found = await detail(van, order_id)
    # Only 20 of the 60 rupees were left to give back.
    assert [r["amount_paise"] for r in found["refunds"]] == [4000, 2000]
    assert found["order"]["cod_due_paise"] == 32000


async def test_rounds_can_be_made_again_after_an_order_in_one_was_cancelled(
    customer: Customer, van: Van
) -> None:
    gone = await customer.order(toor_dal_1kg=2)
    stays = await customer.order(toor_dal_1kg=1)
    await van.close_orders()
    await van.build()
    dal = await item_id(van, gone, "Toor Dal")
    short = {"items": [{"item_id": dal, "packed_qty": 0}]}
    await van.admin.post(f"/admin/orders/{gone}/short-items", short)

    assert (await van.status())["unassigned_count"] == 0
    assert [batch["stop_count"] for batch in await van.build()] == [1]
    assert (await van.stop_of(stays))["sequence"] == 1
