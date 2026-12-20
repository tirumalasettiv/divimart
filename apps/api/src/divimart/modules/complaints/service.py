from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import app_settings, audit
from divimart.core.errors import ApiError, InvalidTransition, NotFound
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.integrations.storage import Storage
from divimart.modules.complaints.models import Complaint
from divimart.modules.complaints.schemas import (
    ComplaintIn,
    ComplaintOut,
    ComplaintReason,
    ComplaintStatus,
    ResolveIn,
)
from divimart.modules.media import service as media
from divimart.modules.notifications import service as notifications
from divimart.modules.orders import service as orders
from divimart.modules.payments import service as payments
from divimart.modules.slots import service as slots

_WINDOW = timedelta(hours=24)


class TooLateToComplain(ApiError):
    status, code = 409, "complaint_window_closed"
    title_en = "Problems can be reported within 24 hours of the delivery."
    title_te = "డెలివరీ అయిన 24 గంటల్లోపు మాత్రమే సమస్యలు చెప్పవచ్చు."


class AlreadyReported(ApiError):
    status, code = 409, "already_reported"
    title_en = "You have already told us about this item."
    title_te = "ఈ వస్తువు గురించి ఇప్పటికే చెప్పారు."


class RefundAboveItem(ApiError):
    status, code = 422, "refund_above_item"
    title_en = "That is more than the customer paid for this item."
    title_te = "ఈ వస్తువుకు కస్టమర్ చెల్లించిన దానికంటే అది ఎక్కువ."


@dataclass(frozen=True)
class FoundComplaint:
    complaint: Complaint
    line: orders.DeliveredLine
    replacement_date: date | None

    def out(self) -> ComplaintOut:
        complaint, item = self.complaint, self.line.item
        return ComplaintOut(
            id=complaint.id,
            order_id=item.order_id,
            order_item_id=item.id,
            name_en=item.name_en,
            name_te=item.name_te,
            reason=cast(ComplaintReason, complaint.reason),
            note=complaint.note,
            status=cast(ComplaintStatus, complaint.status),
            refund_paise=complaint.refund_paise,
            replacement_date=self.replacement_date,
            answer=complaint.answer,
            made_at=complaint.created_at,
        )


async def report(session: AsyncSession, *, actor: Actor, body: ComplaintIn) -> FoundComplaint:
    line = await orders.get_delivered_line(session, body.order_item_id)
    if line.order.user_id != actor.user_id:
        raise NotFound
    if line.delivered_at + _WINDOW < utc_now():
        raise TooLateToComplain
    photo = await media.get_own(
        session, uploader_id=actor.user_id, asset_id=body.photo_id, kind="complaint_photo"
    )
    complaint_id = await session.scalar(
        insert(Complaint)
        .values(
            order_item_id=line.item.id,
            user_id=actor.user_id,
            reason=body.reason,
            note=body.note,
            photo_id=photo.id,
        )
        .on_conflict_do_nothing()
        .returning(Complaint.id)
    )
    if complaint_id is None:
        raise AlreadyReported
    return await _found(session, await session.get_one(Complaint, complaint_id))


async def list_own(session: AsyncSession, user_id: UUID, order_id: UUID) -> list[FoundComplaint]:
    complaints = await session.scalars(
        select(Complaint).where(Complaint.user_id == user_id).order_by(Complaint.id)
    )
    found = [await _found(session, complaint) for complaint in complaints]
    return [item for item in found if item.line.order.id == order_id]


async def list_all(
    session: AsyncSession, *, is_open: bool, cursor: UUID | None, limit: int
) -> tuple[Sequence[FoundComplaint], UUID | None]:
    query = select(Complaint).order_by(Complaint.id.desc()).limit(limit + 1)
    query = query.where((Complaint.status == "open") if is_open else (Complaint.status != "open"))
    if cursor:
        query = query.where(Complaint.id < cursor)
    complaints = (await session.scalars(query)).all()
    page = [await _found(session, complaint) for complaint in complaints[:limit]]
    return page, page[-1].complaint.id if len(complaints) > limit else None


async def resolve(
    session: AsyncSession, *, actor: Actor, complaint_id: UUID, body: ResolveIn
) -> FoundComplaint:
    complaint = await session.get(Complaint, complaint_id, with_for_update=True)
    if complaint is None:
        raise NotFound
    if complaint.status != "open":
        raise InvalidTransition
    line = await orders.get_delivered_line(session, complaint.order_item_id)
    # Read before anything changes: a query saves what has changed so far, and half an answer is
    # refused.
    months = (await app_settings.load(session)).proof_retention_months
    if body.decision == "refund":
        if body.refund_paise > line.total_paise:
            raise RefundAboveItem
        if line.is_prepaid:
            await payments.refund(
                session,
                actor=actor,
                order_id=line.order.id,
                amount_paise=body.refund_paise,
                reason="complaint",
                note=body.answer,
            )
        complaint.status = "refunded" if line.is_prepaid else "cash_refunded"
        complaint.refund_paise = body.refund_paise
    elif body.decision == "replace":
        next_slot = await slots.current_slot(session)
        complaint.status, complaint.replacement_slot_id = "replaced", next_slot.id
    else:
        complaint.status = "rejected"
    complaint.answer = body.answer
    complaint.resolved_by_id = actor.user_id
    complaint.resolved_at = utc_now()
    complaint.delete_photo_after = utc_now() + timedelta(days=30 * months)
    audit.record(
        session,
        actor=actor,
        action="complaint.resolved",
        entity="complaint",
        entity_id=complaint.id,
        before={"status": "open"},
        after={"status": complaint.status, "refund_paise": complaint.refund_paise},
    )
    await notifications.queue(
        session,
        user_id=complaint.user_id,
        template="complaint_answered",
        event=complaint.id,
        order_number=line.order.order_number,
    )
    await session.flush()
    return await _found(session, complaint)


async def view_photo(session: AsyncSession, *, actor: Actor, complaint_id: UUID) -> UUID:
    complaint = await session.get(Complaint, complaint_id)
    if complaint is None or complaint.photo_id is None:
        raise NotFound
    audit.record(
        session,
        actor=actor,
        action="complaint.photo_viewed",
        entity="complaint",
        entity_id=complaint.id,
    )
    return complaint.photo_id


async def list_replacements(session: AsyncSession, slot_id: UUID) -> list[FoundComplaint]:
    complaints = await session.scalars(
        select(Complaint).where(Complaint.replacement_slot_id == slot_id).order_by(Complaint.id)
    )
    return [await _found(session, complaint) for complaint in complaints]


async def orders_in_dispute(session: AsyncSession) -> set[UUID]:
    """Their proof of delivery is kept until the complaint is settled."""
    items = (
        await session.scalars(select(Complaint.order_item_id).where(Complaint.status == "open"))
    ).all()
    return await orders.orders_of_items(session, items)


async def has_open(session: AsyncSession, user_id: UUID) -> bool:
    found = await session.scalar(
        select(Complaint.id)
        .where(Complaint.user_id == user_id, Complaint.status == "open")
        .limit(1)
    )
    return found is not None


async def forget_customer(session: AsyncSession, user_id: UUID) -> None:
    """Their own words go now, and the photos with the next clean-up."""
    await session.execute(
        update(Complaint)
        .where(Complaint.user_id == user_id)
        .values(note=None, answer=None, delete_photo_after=utc_now())
    )


async def delete_old_photo(session: AsyncSession, storage: Storage, now: datetime) -> bool:
    """One at a time, so a failure cannot bring back a row whose file is already gone."""
    complaint = await session.scalar(
        select(Complaint)
        .where(Complaint.photo_id.is_not(None), Complaint.delete_photo_after <= now)
        .order_by(Complaint.delete_photo_after)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if complaint is None or complaint.photo_id is None:
        return False
    photo_id, complaint.photo_id = complaint.photo_id, None
    await session.flush()
    await media.delete_private(session, storage, photo_id)
    return True


async def count_for_slot(session: AsyncSession, slot_id: UUID) -> int:
    items = await session.scalars(select(Complaint.order_item_id))
    return len(await orders.items_in_slot(session, slot_id, items.all()))


async def _found(session: AsyncSession, complaint: Complaint) -> FoundComplaint:
    line = await orders.get_delivered_line(session, complaint.order_item_id)
    slot_id = complaint.replacement_slot_id
    return FoundComplaint(
        complaint,
        line,
        (await slots.get_slot(session, slot_id)).delivery_date if slot_id else None,
    )


async def delete_unused_photo(session: AsyncSession, storage: Storage, now: datetime) -> bool:
    return await media.delete_unused(
        session,
        storage,
        kinds=["complaint_photo"],
        before=now - media.UNUSED_KEPT_FOR,
        used=[select(Complaint.photo_id).where(Complaint.photo_id.is_not(None))],
    )
