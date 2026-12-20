from collections.abc import Sequence
from datetime import date, datetime
from typing import Literal
from uuid import UUID

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import audit
from divimart.core.errors import ApiError, InvalidTransition, NotFound
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.modules.slots.domain import Schedule, next_week
from divimart.modules.slots.models import DeliverySlot, ScheduleSetting

log = structlog.stdlib.get_logger()

type SlotProgress = Literal["dispatched", "completed"]


class SlotClosed(ApiError):
    status, code = 409, "slot_closed"
    title_en = "Orders for this delivery have closed. Please try again in a minute."
    title_te = "ఈ డెలివరీకి ఆర్డర్లు ముగిశాయి. ఒక నిమిషం తర్వాత ప్రయత్నించండి."


async def current_slot(session: AsyncSession) -> DeliverySlot:
    slot = await session.scalar(select(DeliverySlot).where(DeliverySlot.status == "open"))
    if slot is None:
        raise SlotClosed
    return slot


async def hold_open_slot(session: AsyncSession, now: datetime) -> DeliverySlot:
    """For placing an order. The slot cannot be closed until this transaction ends, and an order
    made after the cutoff is refused even if the closing job has not run yet.
    """
    slot = await session.scalar(
        select(DeliverySlot).where(DeliverySlot.status == "open").with_for_update(read=True)
    )
    if slot is None or slot.cutoff_at <= now:
        raise SlotClosed
    return slot


async def get_slot(session: AsyncSession, slot_id: UUID) -> DeliverySlot:
    return (await session.scalars(select(DeliverySlot).where(DeliverySlot.id == slot_id))).one()


async def list_newest(session: AsyncSession, limit: int) -> Sequence[DeliverySlot]:
    return (
        await session.scalars(
            select(DeliverySlot).order_by(DeliverySlot.week_start.desc()).limit(limit)
        )
    ).all()


async def hold_slot(
    session: AsyncSession, slot_id: UUID, *, for_update: bool = False
) -> DeliverySlot:
    """The slot as it is now. It cannot close until this transaction ends."""
    return (
        await session.scalars(
            select(DeliverySlot)
            .where(DeliverySlot.id == slot_id)
            .with_for_update(read=not for_update)
            .execution_options(populate_existing=True)
        )
    ).one()


async def close_due_slot(session: AsyncSession, now: datetime) -> UUID | None:
    """Closes the open slot if its cutoff has passed and makes sure another one is open.

    Returns the slot it closed. Safe to run twice at once: the second run finds nothing to do.
    """
    slot = await _hold_for_closing(session)
    if slot and slot.cutoff_at > now:
        return None
    return await _close(session, slot, now, actor=None, reason=None)


async def close_early(session: AsyncSession, slot_id: UUID, *, actor: Actor, reason: str) -> UUID:
    """An admin closes the open slot before its cutoff."""
    slot = await _hold_for_closing(session)
    if slot is None or slot.id != slot_id:
        raise InvalidTransition
    await _close(session, slot, utc_now(), actor=actor, reason=reason)
    return slot.id


async def _hold_for_closing(session: AsyncSession) -> DeliverySlot | None:
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended("divimart.close_due_slot", 0)))
    )
    slot: DeliverySlot | None = await session.scalar(
        select(DeliverySlot).where(DeliverySlot.status == "open").with_for_update()
    )
    return slot


async def _close(
    session: AsyncSession,
    slot: DeliverySlot | None,
    now: datetime,
    *,
    actor: Actor | None,
    reason: str | None,
) -> UUID | None:
    if slot:
        slot.status, slot.closed_at = "closed", now
        audit.record(
            session,
            actor=actor,
            action="slot.closed",
            entity="delivery_slot",
            entity_id=slot.id,
            after={"reason": reason} if reason else None,
        )
        await session.flush()
        log.info("divimart.slots.closed", slot_id=str(slot.id))
    await _open_next(session, now, after=slot.week_start if slot else None)
    return slot.id if slot else None


async def find_slot(session: AsyncSession, slot_id: UUID) -> DeliverySlot:
    slot = await session.get(DeliverySlot, slot_id)
    if slot is None:
        raise NotFound
    return slot


async def advance(session: AsyncSession, slot_id: UUID, status: SlotProgress) -> None:
    """Closed, then dispatched, then completed. Going over the same step again changes nothing."""
    slot = (
        await session.scalars(
            select(DeliverySlot).where(DeliverySlot.id == slot_id).with_for_update()
        )
    ).one()
    steps = ("closed", "dispatched", "completed")
    if slot.status not in steps:
        raise InvalidTransition
    if steps.index(status) > steps.index(slot.status):
        slot.status = status


async def get_schedule(session: AsyncSession, *, for_update: bool = False) -> ScheduleSetting:
    query = select(ScheduleSetting)
    return (await session.scalars(query.with_for_update() if for_update else query)).one()


async def _open_next(session: AsyncSession, now: datetime, *, after: date | None) -> None:
    setting = await get_schedule(session)
    week = next_week(
        now,
        Schedule(
            cutoff_weekday=setting.cutoff_weekday,
            cutoff_time=setting.cutoff_time,
            delivery_weekday=setting.delivery_weekday,
            holidays=setting.holidays,
        ),
        after=after,
    )
    session.add(
        DeliverySlot(
            week_start=week.week_start,
            cutoff_at=week.cutoff_at,
            delivery_date=week.delivery_date,
            status="open",
            closed_at=None,
        )
    )
    await session.flush()
