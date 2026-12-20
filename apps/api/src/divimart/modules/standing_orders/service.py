"""A basket ordered by itself every week: a reminder two days before the cutoff, the order one day
before it, which leaves a day to pay or to cancel.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

import structlog
from sqlalchemy import ColumnElement, delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from divimart.core.errors import ApiError, NotFound, NotSignedIn
from divimart.core.time import INDIA, utc_now
from divimart.modules.auth import service as auth
from divimart.modules.catalog import service as catalog
from divimart.modules.customers import service as customers
from divimart.modules.notifications import service as notifications
from divimart.modules.orders import service as orders
from divimart.modules.slots import service as slots
from divimart.modules.slots.models import DeliverySlot
from divimart.modules.standing_orders.models import StandingOrder, StandingOrderItem
from divimart.modules.standing_orders.schemas import StandingWeek

log = structlog.stdlib.get_logger()

_PLACED_BEFORE = timedelta(days=1)
_REMINDED_BEFORE = timedelta(days=2)


class TooLateToSkip(ApiError):
    status, code = 409, "too_late_to_skip"
    title_en = "This week's order is already settled. You can cancel it under Your orders."
    title_te = "ఈ వారం ఆర్డర్ ఇప్పటికే ఖరారైంది. మీ ఆర్డర్లలో దాన్ని రద్దు చేయవచ్చు."


@dataclass(frozen=True)
class Planned:
    standing: StandingOrder
    slot: DeliverySlot
    quote: orders.Quote
    off_sale: Sequence[tuple[catalog.SaleItem, int]]
    """What is in the basket but not sold right now, and how many."""

    @property
    def places_at(self) -> datetime:
        return _places_at(self.slot)

    @property
    def week(self) -> StandingWeek:
        if self.standing.last_slot_id != self.slot.id:
            return "planned"
        return cast(StandingWeek, self.standing.last_result)


def _places_at(slot: DeliverySlot) -> datetime:
    return slot.cutoff_at - _PLACED_BEFORE


def _day_in_india(at: datetime) -> str:
    return at.astimezone(INDIA).date().isoformat()


async def find(session: AsyncSession, user_id: UUID) -> Planned | None:
    standing = await session.scalar(
        select(StandingOrder)
        .where(StandingOrder.user_id == user_id)
        .options(selectinload(StandingOrder.items))
        .execution_options(populate_existing=True)
    )
    if standing is None:
        return None
    quantities = _quantities(standing)
    quote = await _quote(session, user_id, quantities)
    missing = quantities.keys() - {line.item.variant_id for line in quote.cart.lines}
    return Planned(
        standing,
        await slots.current_slot(session),
        quote,
        [
            (item, quantities[variant_id])
            for variant_id, item in (await catalog.get_any_items(session, missing)).items()
        ],
    )


async def save(
    session: AsyncSession,
    user_id: UUID,
    *,
    address_id: UUID,
    quantities: Mapping[UUID, int],
    pay_all_online: bool,
) -> None:
    """Replaces the basket. A new one saved after this week's order was due starts next week. What
    is off sale for a while may stay in it.
    """
    await customers.get_address(session, user_id, address_id)
    if (await catalog.get_any_items(session, quantities)).keys() != quantities.keys():
        raise NotFound
    slot = await slots.current_slot(session)
    is_late = utc_now() >= _places_at(slot)
    wishes = {"address_id": address_id, "pay_all_online": pay_all_online}
    standing_id = await session.scalar(
        insert(StandingOrder)
        .values(
            user_id=user_id,
            last_slot_id=slot.id if is_late else None,
            last_result="skipped" if is_late else None,
            **wishes,
        )
        .on_conflict_do_update(index_elements=[StandingOrder.user_id], set_=wishes)
        .returning(StandingOrder.id)
    )
    await session.execute(
        delete(StandingOrderItem).where(StandingOrderItem.standing_order_id == standing_id)
    )
    session.add_all(
        StandingOrderItem(standing_order_id=standing_id, variant_id=variant_id, qty=qty)
        for variant_id, qty in quantities.items()
    )
    await session.flush()


async def stop(session: AsyncSession, user_id: UUID) -> None:
    mine = select(StandingOrder.id).where(StandingOrder.user_id == user_id).with_for_update()
    standing_id = await session.scalar(mine)
    if standing_id is None:
        return
    await session.execute(
        delete(StandingOrderItem).where(StandingOrderItem.standing_order_id == standing_id)
    )
    await session.execute(delete(StandingOrder).where(StandingOrder.id == standing_id))


async def skip(session: AsyncSession, user_id: UUID, *, is_skipped: bool) -> None:
    """Leaves out this week's order, or takes that back."""
    standing = await session.scalar(
        select(StandingOrder).where(StandingOrder.user_id == user_id).with_for_update()
    )
    if standing is None:
        raise NotFound
    slot = await slots.current_slot(session)
    is_settled = standing.last_slot_id == slot.id and standing.last_result != "skipped"
    # Settled may also mean ordered, and the cutoff moved later since.
    if is_settled or utc_now() >= _places_at(slot):
        raise TooLateToSkip
    standing.last_slot_id = slot.id if is_skipped else None
    standing.last_result = "skipped" if is_skipped else None
    await session.flush()


async def give_up_week(session: AsyncSession, slot_id: UUID) -> None:
    """An admin closed this delivery early, before these baskets were ordered."""
    slot = await slots.find_slot(session, slot_id)
    lost = await session.execute(
        update(StandingOrder)
        .where(_is_waiting_for(slot))
        .values(last_slot_id=slot.id, last_result="failed")
        .returning(StandingOrder.user_id)
    )
    for user_id in lost.scalars().all():
        await notifications.queue(
            session,
            user_id=user_id,
            template="weekly_order_closed",
            event=f"{slot.id}:{user_id}",
            delivery_date=slot.delivery_date.isoformat(),
        )


async def list_waiting(
    session: AsyncSession, now: datetime, *, within: timedelta
) -> Sequence[UUID]:
    """Baskets not yet finished with the open delivery, once its cutoff is this near."""
    try:
        slot = await slots.current_slot(session)
    except slots.SlotClosed:
        return []
    if not _is_near(slot, now, within):
        return []
    waiting = select(StandingOrder.id).where(_is_waiting_for(slot)).order_by(StandingOrder.id)
    return (await session.scalars(waiting)).all()


async def list_to_remind(session: AsyncSession, now: datetime) -> Sequence[UUID]:
    return await list_waiting(session, now, within=_REMINDED_BEFORE)


async def list_to_place(session: AsyncSession, now: datetime) -> Sequence[UUID]:
    return await list_waiting(session, now, within=_PLACED_BEFORE)


async def remind(session: AsyncSession, standing_id: UUID, now: datetime) -> None:
    """Once per delivery, while there is still time to change the basket."""
    slot = await slots.current_slot(session)
    if not _is_near(slot, now, _REMINDED_BEFORE) or now >= _places_at(slot):
        return
    standing = await _hold(session, standing_id, slot)
    if standing is None:
        return
    quote = await _quote(session, standing.user_id, _quantities(standing))
    if not quote.cart.lines:
        return
    await notifications.queue(
        session,
        user_id=standing.user_id,
        template="weekly_order_soon",
        event=f"{slot.id}:{standing.user_id}",
        total_paise=quote.cart.total_paise,
        order_date=_day_in_india(_places_at(slot)),
        delivery_date=slot.delivery_date.isoformat(),
        path="/weekly-order",
    )


async def place(session: AsyncSession, standing_id: UUID, now: datetime) -> None:
    """Orders what is in stock. What is not is left out, and the customer is told."""
    user_id = await session.scalar(
        select(StandingOrder.user_id).where(StandingOrder.id == standing_id)
    )
    if user_id is None:
        return
    try:
        # The account first, as when its customer orders or deletes it, so nothing can deadlock.
        await auth.hold_account(session, user_id)
        slot = await slots.hold_open_slot(session, now)
    except (NotSignedIn, slots.SlotClosed):
        return
    # The delivery it was listed for may have closed since, and the next one is a week away.
    if not _is_near(slot, now, _PLACED_BEFORE):
        return
    standing = await _hold(session, standing_id, slot)
    if standing is None:
        return
    slot_id = slot.id
    cutoff_date = _day_in_india(slot.cutoff_at)
    wanted = _quantities(standing)
    on_sale = await catalog.get_sale_items(session, wanted)
    quantities = {
        variant_id: min(wanted[variant_id], item.available_qty)
        for variant_id, item in on_sale.items()
        if item.available_qty > 0
    }
    result: StandingWeek = "placed"
    try:
        async with session.begin_nested():
            placed = await orders.place_weekly(
                session,
                user_id=user_id,
                address_id=standing.address_id,
                quantities=quantities,
                pay_all_online=standing.pay_all_online,
            )
    except catalog.OutOfStock:
        # Somebody took the last one just now. The next run orders what is left.
        return
    except ApiError as exc:
        log.warning("divimart.standing_orders.not_placed", code=exc.code, user_id=str(user_id))
        result = "failed"
        await notifications.queue(
            session,
            user_id=user_id,
            template="weekly_order_failed",
            event=f"{slot_id}:{user_id}",
            cutoff_date=cutoff_date,
            path="/",
        )
    else:
        if quantities != wanted:
            await notifications.queue(
                session,
                user_id=user_id,
                template="weekly_order_short",
                event=placed.order.id,
                order_number=placed.order.order_number,
                order_id=str(placed.order.id),
            )
    await session.execute(
        update(StandingOrder)
        .where(StandingOrder.id == standing_id)
        .values(last_slot_id=slot_id, last_result=result)
    )


def _is_near(slot: DeliverySlot, now: datetime, within: timedelta) -> bool:
    return timedelta(0) < slot.cutoff_at - now <= within


def _is_waiting_for(slot: DeliverySlot) -> ColumnElement[bool]:
    return or_(StandingOrder.last_slot_id.is_(None), StandingOrder.last_slot_id != slot.id)


async def _hold(
    session: AsyncSession, standing_id: UUID, slot: DeliverySlot
) -> StandingOrder | None:
    standing: StandingOrder | None = await session.scalar(
        select(StandingOrder)
        .where(StandingOrder.id == standing_id, _is_waiting_for(slot))
        .options(selectinload(StandingOrder.items))
        .with_for_update()
    )
    return standing


async def _quote(
    session: AsyncSession, user_id: UUID, quantities: Mapping[UUID, int]
) -> orders.Quote:
    """Packs no longer sold drop out, as they do in the cart."""
    on_sale = await catalog.get_sale_items(session, quantities)
    return await orders.quote_items(
        session,
        user_id=user_id,
        quantities={pack: qty for pack, qty in quantities.items() if pack in on_sale},
    )


def _quantities(standing: StandingOrder) -> dict[UUID, int]:
    return {item.variant_id: item.qty for item in standing.items}
