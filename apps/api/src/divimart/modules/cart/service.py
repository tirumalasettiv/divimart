from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import app_settings
from divimart.core.errors import NotFound
from divimart.modules.cart.domain import CartLine, FeeRule, PricedCart
from divimart.modules.cart.models import CartItem
from divimart.modules.catalog import service as catalog


async def get_cart(session: AsyncSession, user_id: UUID) -> PricedCart:
    """Priced from the catalog on every read. Items no longer on sale drop out."""
    rows = (
        await session.scalars(
            select(CartItem)
            .where(CartItem.user_id == user_id)
            .order_by(CartItem.id)
            .execution_options(populate_existing=True)
        )
    ).all()
    items = await catalog.get_sale_items(session, [row.variant_id for row in rows])
    lines = [
        CartLine(items[row.variant_id], row.qty, row.seen_price_paise)
        for row in rows
        if row.variant_id in items
    ]
    return PricedCart(lines, await _fee_rule(session))


async def price(session: AsyncSession, quantities: Mapping[UUID, int]) -> PricedCart:
    """A cart that is not saved, for an order taken over the phone."""
    items = await catalog.get_sale_items(session, quantities)
    if items.keys() != quantities.keys():
        raise NotFound
    lines = [CartLine(item, quantities[key], item.price_paise) for key, item in items.items()]
    return PricedCart(lines, await _fee_rule(session))


async def _fee_rule(session: AsyncSession) -> FeeRule:
    setting = await app_settings.load(session)
    return FeeRule(
        free_from_paise=setting.delivery_fee_free_from_paise, percent=setting.delivery_fee_percent
    )


async def replace_cart(
    session: AsyncSession, user_id: UUID, quantities: Mapping[UUID, int]
) -> None:
    # One change at a time per customer: two open tabs would otherwise insert the same line twice.
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(f"cart:{user_id}", 0)))
    )
    kept = {
        row.variant_id: row
        for row in await session.scalars(select(CartItem).where(CartItem.user_id == user_id))
    }
    items = await catalog.get_sale_items(session, quantities)
    for variant_id, row in kept.items():
        if variant_id not in items:
            await session.delete(row)
    for variant_id, item in items.items():
        row = kept.get(variant_id) or CartItem(user_id=user_id, variant_id=variant_id)
        row.qty = quantities[variant_id]
        row.seen_price_paise = item.price_paise
        session.add(row)
    await session.flush()


async def mark_prices_seen(session: AsyncSession, user_id: UUID, cart: PricedCart) -> None:
    for line in cart.lines:
        if line.price_changed:
            await session.execute(
                update(CartItem)
                .where(CartItem.user_id == user_id, CartItem.variant_id == line.item.variant_id)
                .values(seen_price_paise=line.item.price_paise)
            )


async def clear_cart(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(delete(CartItem).where(CartItem.user_id == user_id))


async def users_with_items(session: AsyncSession) -> set[UUID]:
    return set(await session.scalars(select(CartItem.user_id).distinct()))
