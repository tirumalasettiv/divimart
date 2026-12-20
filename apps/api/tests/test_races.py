"""Two things at once. Each of these went wrong before the lock it needs was added."""

import asyncio
from uuid import UUID

import pytest
from sqlalchemy import text

from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from divimart.core.security import Actor
from divimart.modules.catalog import service as catalog
from divimart.modules.delivery import service as delivery
from divimart.modules.payments import webhooks
from tests.shop import Customer, execute
from tests.van import Van, detail, item_id

PATIENCE = 10


async def admin_actor(sessions: SessionFactory) -> Actor:
    [(admin_id,)] = await execute(sessions, "SELECT id FROM app_user WHERE role = 'admin'")
    return Actor(admin_id, Role.ADMIN)


async def test_a_payment_confirmed_while_orders_close_is_packed_with_the_rest(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    order_id = await customer.order(tomato_1kg=2, pay_all_online=True)
    await customer.pay(order_id)
    [(event_id,)] = await execute(sessions, "SELECT id FROM webhook_event")
    van.slot_id = (await van.admin.get("/admin/slots/current/summary")).json()["slot_id"]
    path = f"/admin/slots/{van.slot_id}/close"

    async with sessions() as session:
        await webhooks.process(session, event_id)
        closing = asyncio.create_task(van.admin.post(path, {"reason": "Test"}))
        await asyncio.sleep(0.2)
        assert not closing.done()
        await session.commit()
    assert (await asyncio.wait_for(closing, PATIENCE)).status_code == 204

    assert (await detail(van, order_id))["order"]["status"] == "locked"


async def test_packing_everything_waits_for_a_customer_ordering_the_same_goods(
    customer: Customer, van: Van, monkeypatch: pytest.MonkeyPatch
) -> None:
    packs = {sku: UUID(await customer.variant(sku)) for sku in ("toor-dal-1kg", "tomato-1kg")}
    low, high = (sku.replace("-", "_") for sku in sorted(packs, key=lambda sku: packs[sku]))
    # Packed in this order, the first takes the pack the customer wants last.
    for sku in (high, low):
        await customer.pay(await customer.order(pay_all_online=True, **{sku: 1}))
    await van.worker.run_until_idle()
    await van.close_orders()

    has_first = asyncio.Event()
    reserve = catalog._reserve

    async def slowly(*args: object) -> bool:
        reserved = await reserve(*args)  # type: ignore[arg-type]
        has_first.set()
        await asyncio.sleep(0.2)
        return reserved

    monkeypatch.setattr(catalog, "_reserve", slowly)
    await customer.fill_cart(**{low: 1, high: 1})
    ordering = asyncio.create_task(customer.place_order(pay_all_online=True))
    await has_first.wait()
    packed = await van.admin.post(f"/admin/slots/{van.slot_id}/pack")

    assert (await asyncio.wait_for(ordering, PATIENCE)).status_code == 201
    assert packed.json() == {"packed_count": 2}


async def test_two_rounds_counted_at_once_still_complete_the_week(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    await customer.order(toor_dal_1kg=2)
    await van.leave()
    await execute(
        sessions,
        "INSERT INTO delivery_batch (id, slot_id, route_code, rider_id, status) "
        "SELECT uuidv7(), slot_id, 'ZZ', rider_id, 'out' FROM delivery_batch",
    )
    await execute(sessions, "UPDATE delivery_stop SET status = 'delivered'")
    await execute(sessions, "UPDATE customer_order SET status = 'delivered'")
    first, second = [row[0] for row in await execute(sessions, "SELECT id FROM delivery_batch")]
    actor = await admin_actor(sessions)

    async def count(batch_id: UUID, pause: float) -> None:
        async with sessions() as session:
            await delivery.reconcile(
                session, actor=actor, batch_id=batch_id, cash_paise=0, upi_paise=0, note=None
            )
            await asyncio.sleep(pause)
            await session.commit()

    await asyncio.wait_for(asyncio.gather(count(first, 0.2), count(second, 0)), PATIENCE)

    assert (await van.status())["slot_status"] == "completed"


async def test_a_substitute_is_taken_only_after_the_payment(
    customer: Customer, van: Van, sessions: SessionFactory
) -> None:
    """Packs come last. Taken any earlier, two people who each wait for the other get stuck."""
    await customer.patch("/me", {"substitution_default": "replace_similar"})
    order_id = await customer.order(toor_dal_1kg=2)
    await van.close_orders()
    item = {
        "item_id": await item_id(van, order_id, "Toor Dal"),
        "packed_qty": 0,
        "substitute_variant_id": await customer.variant("moong-dal-1kg"),
    }
    path = f"/admin/orders/{order_id}/short-items"

    async with sessions() as session:
        await session.execute(text("SELECT id FROM payment FOR UPDATE"))
        replacing = asyncio.create_task(van.admin.post(path, {"items": [item]}))
        await asyncio.sleep(0.3)
        assert not replacing.done()
        await session.execute(
            text("SELECT id FROM product_variant ORDER BY id FOR UPDATE NOWAIT"),
        )
        await session.commit()

    assert (await asyncio.wait_for(replacing, PATIENCE)).status_code == 204
