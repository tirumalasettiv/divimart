"""TC-ADM-07. An item that ran out is replaced, if the customer said so, and never costs more."""

from typing import Any

from divimart.core.db import SessionFactory
from tests.shop import Customer, Phone, execute
from tests.van import Order, Van, detail, item_id


async def order_with_wish(customer: Customer, wish: str | None, **cart: int) -> str:
    """Pays cash for rice and pulses. The wish is for everything in the cart."""
    await customer.fill_cart(**cart)
    wishes = [
        {"variant_id": await customer.variant(sku.replace("_", "-")), "pref": wish} for sku in cart
    ]
    body = {"address_id": customer.address_id, "pay_all_online": False}
    response = await customer.post("/orders", body | ({"substitutions": wishes} if wish else {}))
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def replace(van: Van, order_id: str, name: str, packed: int, variant_id: str) -> Any:
    item = {
        "item_id": await item_id(van, order_id, name),
        "packed_qty": packed,
        "substitute_variant_id": variant_id,
    }
    return await van.admin.post(f"/admin/orders/{order_id}/short-items", {"items": [item]})


async def test_a_cheaper_substitute_lowers_the_cash_due(
    customer: Customer, van: Van, phone: Phone, sessions: SessionFactory
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=2)
    await van.close_orders()
    await van.worker.run_until_idle()
    phone.messages.clear()

    response = await replace(van, order_id, "Toor Dal", 1, await customer.variant("moong-dal-1kg"))
    await van.worker.run_until_idle()

    assert response.status_code == 204, response.text
    order = (await detail(van, order_id))["order"]
    toor, moong = order["items"]
    assert (toor["final_qty"], moong["name_en"], moong["final_qty"]) == (1, "Moong Dal", 1)
    assert (moong["unit_price_paise"], moong["substitute_for_item_id"]) == (13000, toor["id"])
    assert order["cod_due_paise"] == 16000 + 13000
    assert any("something similar" in text and "Rs 290" in text for _, text in phone.messages)

    await van.pack()
    stock = "SELECT stock_qty, reserved_qty FROM product_variant WHERE sku = 'moong-dal-1kg'"
    assert [tuple(row) for row in await execute(sessions, stock)] == [(49, 0)]


async def test_a_dearer_substitute_costs_what_the_missing_item_did(
    customer: Customer, van: Van
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", moong_dal_1kg=2)
    await van.close_orders()

    await replace(van, order_id, "Moong Dal", 0, await customer.variant("toor-dal-1kg"))

    order = (await detail(van, order_id))["order"]
    assert order["items"][1]["unit_price_paise"] == 13000
    assert (order["status"], order["cod_due_paise"]) == ("locked", 2 * 13000 + 2600)


async def test_the_difference_on_a_prepaid_item_is_refunded(customer: Customer, van: Van) -> None:
    order_id = await order_with_wish(customer, "replace_similar", tomato_1kg=2, toor_dal_1kg=1)
    await customer.pay(order_id)
    await van.worker.run_until_idle()
    await van.close_orders()

    await replace(van, order_id, "Tomato", 0, await customer.variant("brinjal-500g"))

    found = await detail(van, order_id)
    assert [r["amount_paise"] for r in found["refunds"]] == [2 * 500]
    assert found["order"]["status"] == "locked"


async def test_only_similar_items_in_stock_are_offered(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=1)
    await execute(sessions, "UPDATE product_variant SET stock_qty = 0 WHERE sku = 'urad-dal-1kg'")
    await van.close_orders()
    item = await item_id(van, order_id, "Toor Dal")

    offered = (await van.admin.get(f"/admin/orders/{order_id}/items/{item}/substitutes")).json()

    assert [(o["name_en"], o["price_paise"]) for o in offered] == [("Moong Dal", 13000)]


async def test_a_customer_who_wants_a_refund_gets_no_substitute(
    customer: Customer, van: Van
) -> None:
    order_id = await order_with_wish(customer, None, toor_dal_1kg=2)
    await van.close_orders()

    response = await replace(van, order_id, "Toor Dal", 1, await customer.variant("moong-dal-1kg"))

    assert response.json()["code"] == "substitute_not_wanted"
    assert (await detail(van, order_id))["order"]["items"][0]["final_qty"] == 2


async def test_rice_does_not_replace_dal(customer: Customer, van: Van) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=2)
    await van.close_orders()

    rice = await customer.variant("sona-masoori-rice-5kg")
    response = await replace(van, order_id, "Toor Dal", 1, rice)

    assert response.json()["code"] == "substitute_not_similar"


async def test_a_substitute_that_is_gone_changes_nothing(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=2)
    await van.close_orders()
    await execute(sessions, "UPDATE product_variant SET stock_qty = 1 WHERE sku = 'moong-dal-1kg'")

    response = await replace(van, order_id, "Toor Dal", 0, await customer.variant("moong-dal-1kg"))

    assert response.json()["code"] == "out_of_stock"
    order = (await detail(van, order_id))["order"]
    assert (len(order["items"]), order["cod_due_paise"]) == (1, 32000)


async def test_a_substitute_can_run_out_too_and_each_text_is_sent(
    customer: Customer, van: Van, phone: Phone
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=2)
    await van.close_orders()
    await van.worker.run_until_idle()
    phone.messages.clear()
    moong = await customer.variant("moong-dal-1kg")
    await replace(van, order_id, "Toor Dal", 1, moong)

    again = await replace(van, order_id, "Moong Dal", 0, await customer.variant("urad-dal-1kg"))
    item = await item_id(van, order_id, "Moong Dal")
    path = f"/admin/orders/{order_id}/short-items"
    gone = await van.admin.post(path, {"items": [{"item_id": item, "packed_qty": 0}]})
    await van.worker.run_until_idle()

    assert again.json()["code"] == "substitute_not_wanted"
    assert gone.status_code == 204
    assert (await detail(van, order_id))["order"]["cod_due_paise"] == 16000
    assert len(phone.messages) == 2


async def test_the_profile_holds_the_usual_wish_and_the_order_can_differ(
    customer: Customer, van: Van
) -> None:
    """FR-11"""
    assert (await customer.get("/me")).json()["substitution_default"] == "refund"
    changed = await customer.patch("/me", {"substitution_default": "replace_similar"})
    assert changed.status_code == 204

    usual = await order_with_wish(customer, None, toor_dal_1kg=1)
    other = await order_with_wish(customer, "refund", toor_dal_1kg=1)

    wishes = [
        (await customer.get(f"/orders/{order_id}")).json()["items"][0]["substitution_pref"]
        for order_id in (usual, other)
    ]
    assert wishes == ["replace_similar", "refund"]
    await customer.fill_cart(toor_dal_1kg=1)
    quote = (await customer.post("/checkout/quote")).json()
    assert quote["substitution_default"] == "replace_similar"


async def test_ordering_again_asks_for_what_was_ordered_not_what_came(
    customer: Customer, van: Van, paid_order: Order
) -> None:
    order_id = await order_with_wish(customer, "replace_similar", toor_dal_1kg=2)
    await van.close_orders()
    await replace(van, order_id, "Toor Dal", 0, await customer.variant("moong-dal-1kg"))
    await van.pack()
    [batch] = await van.build()
    await van.admin.patch(f"/admin/batches/{batch['id']}", {"rider_id": van.rider_id})
    await van.admin.post(f"/admin/batches/{batch['id']}/dispatch")
    body = await van.outcome(cod_collected_paise=26000, cod_mode="cash")
    assert (await van.record(order_id, body)).status_code == 200

    cart = (await customer.post("/cart/reorder-last")).json()

    assert [(line["name_en"], line["qty"]) for line in cart["lines"]] == [("Toor Dal", 2)]
