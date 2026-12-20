"""From packed orders to reconciled rounds."""

from collections.abc import Collection, Sequence
from datetime import datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import app_settings, audit
from divimart.core.db_types import OrderStatus
from divimart.core.errors import ApiError, InsufficientRole, InvalidTransition, NotFound
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.integrations.storage import Storage
from divimart.modules.auth import service as auth
from divimart.modules.delivery.domain import distance_m
from divimart.modules.delivery.models import (
    CodHandover,
    DeliveryBatch,
    DeliveryStop,
    ManifestPhoto,
    ProofOfDelivery,
)
from divimart.modules.delivery.schemas import PaperOutcomeIn, RiderOutcomeIn
from divimart.modules.media import service as media
from divimart.modules.notifications import service as notifications
from divimart.modules.orders import service as orders
from divimart.modules.payments import service as payments
from divimart.modules.slots import service as slots
from divimart.modules.zones import service as zones

log = structlog.stdlib.get_logger()

_IN_A_ROUND = (OrderStatus.LOCKED, OrderStatus.PACKED)


class PackFirst(ApiError):
    status, code = 409, "orders_not_packed"
    title_en = "Pack every order in this round before it goes out."
    title_te = "ఈ రౌండ్ బయలుదేరే ముందు అన్ని ఆర్డర్లు ప్యాక్ చేయండి."


class RiderNeeded(ApiError):
    status, code = 409, "rider_needed"
    title_en = "Choose a rider for this round first."
    title_te = "ముందుగా ఈ రౌండ్‌కు రైడర్‌ను ఎంచుకోండి."


class PhotoRequired(ApiError):
    status, code = 422, "photo_required"
    title_en = "Please take a photo of where you are."
    title_te = "దయచేసి మీరున్న చోటు ఫోటో తీయండి."


class PhotoReused(ApiError):
    status, code = 422, "photo_reused"
    title_en = "This photo was used at another stop. Please take a new one."
    title_te = "ఈ ఫోటో వేరే చోట వాడారు. దయచేసి కొత్తది తీయండి."


class SignatureReused(ApiError):
    status, code = 422, "signature_reused"
    title_en = "This signature was used at another stop. Please ask the customer to sign."
    title_te = "ఈ సంతకం వేరే చోట వాడారు. దయచేసి కస్టమర్ సంతకం తీసుకోండి."


class TooMuchCollected(ApiError):
    status, code = 422, "too_much_collected"
    title_en = "That is more than is due for this order."
    title_te = "ఈ ఆర్డర్‌కు రావలసిన దానికంటే అది ఎక్కువ."


class ShortReasonRequired(ApiError):
    status, code = 422, "short_reason_required"
    title_en = "Say why less was collected than is due."
    title_te = "రావలసిన దానికంటే తక్కువ ఎందుకు తీసుకున్నారో చెప్పండి."


class NothingAccepted(ApiError):
    status, code = 422, "nothing_accepted"
    title_en = "If the customer took nothing, mark the delivery as failed."
    title_te = "కస్టమర్ ఏమీ తీసుకోకపోతే, డెలివరీ విఫలమైందని గుర్తించండి."


class AlreadyRecorded(ApiError):
    status, code = 409, "already_recorded"
    title_en = "This stop was already recorded. The admin has been told about the difference."
    title_te = "ఈ చోటు ఇప్పటికే నమోదైంది. తేడా గురించి అడ్మిన్‌కు తెలిపాము."


class RoundReconciled(ApiError):
    status, code = 409, "round_reconciled"
    title_en = "This round is closed. Please call the admin."
    title_te = "ఈ రౌండ్ ముగిసింది. దయచేసి అడ్మిన్‌కు కాల్ చేయండి."


class StopsLeft(ApiError):
    status, code = 409, "stops_left"
    title_en = "Record every stop of this round first."
    title_te = "ముందుగా ఈ రౌండ్‌లోని ప్రతి చోటునూ నమోదు చేయండి."


class NoteRequired(ApiError):
    status, code = 422, "note_required"
    title_en = "The money does not match. Write down why."
    title_te = "డబ్బు సరిపోలడం లేదు. కారణం రాయండి."


async def build_batches(session: AsyncSession, *, actor: Actor, slot_id: UUID) -> None:
    """One round per route, its stops by village. Run again, it adds orders that came in since, such
    as one whose payment arrived after the cutoff. A round that is out is left alone.
    """
    slot = await slots.find_slot(session, slot_id)
    if slot.status not in ("closed", "dispatched"):
        raise InvalidTransition
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(f"batches:{slot_id}", 0)))
    )
    booked = await orders.list_for_slot(session, slot_id)
    batches = {batch.route_code: batch for batch in await _batches(session, slot_id)}
    placed = set(
        await session.scalars(
            select(DeliveryStop.order_id).where(
                DeliveryStop.order_id.in_([b.order.id for b in booked])
            )
        )
    )
    for found in booked:
        order = found.order
        if order.id in placed or order.status not in _IN_A_ROUND:
            continue
        route = order.address_snapshot["route_code"]
        batch = batches.get(route)
        if batch is None:
            batch = batches[route] = DeliveryBatch(
                slot_id=slot_id, route_code=route, rider_id=None, status="planned"
            )
            session.add(batch)
            await session.flush()
        if batch.status != "planned":
            continue
        session.add(DeliveryStop(batch_id=batch.id, order_id=order.id, sequence=0))
    place = {found.order.id: number for number, found in enumerate(booked)}
    await session.flush()
    for batch in batches.values():
        if batch.status != "planned":
            continue
        stops = await _stops(session, batch.id)
        for stop in stops:
            # Cancelled since, because not one item of it could be packed.
            if stop.order_id not in place:
                await session.delete(stop)
        going = sorted((s for s in stops if s.order_id in place), key=lambda s: place[s.order_id])
        for sequence, stop in enumerate(going, start=1):
            stop.sequence = sequence
    audit.record(
        session,
        actor=actor,
        action="slot.batches_built",
        entity="delivery_slot",
        entity_id=slot_id,
        after={"routes": sorted(batches)},
    )


async def list_batches(session: AsyncSession, slot_id: UUID) -> Sequence[DeliveryBatch]:
    return await _batches(session, slot_id)


async def count_unassigned(session: AsyncSession, booked: Sequence[orders.BookedOrder]) -> int:
    waiting = {found.order.id for found in booked if found.order.status in _IN_A_ROUND}
    placed = await session.scalars(
        select(DeliveryStop.order_id).where(DeliveryStop.order_id.in_(waiting))
    )
    return len(waiting - set(placed))


async def get_batch(session: AsyncSession, batch_id: UUID) -> DeliveryBatch:
    batch = await session.get(DeliveryBatch, batch_id)
    if batch is None:
        raise NotFound
    return batch


async def get_stops(session: AsyncSession, batch_id: UUID) -> Sequence[DeliveryStop]:
    return await _stops(session, batch_id)


async def get_handover(session: AsyncSession, batch_id: UUID) -> CodHandover | None:
    handover: CodHandover | None = await session.scalar(
        select(CodHandover).where(CodHandover.batch_id == batch_id)
    )
    return handover


async def assign_rider(
    session: AsyncSession, *, actor: Actor, batch_id: UUID, rider_id: UUID
) -> None:
    batch = await _hold_batch(session, batch_id)
    if batch.status != "planned":
        raise InvalidTransition
    rider = await auth.find_rider(session, rider_id)
    audit.record(
        session,
        actor=actor,
        action="batch.rider_assigned",
        entity="delivery_batch",
        entity_id=batch.id,
        before={"rider_id": str(batch.rider_id) if batch.rider_id else None},
        after={"rider_id": str(rider.user_id)},
    )
    batch.rider_id = rider.user_id


async def dispatch(session: AsyncSession, *, actor: Actor, batch_id: UUID) -> None:
    """The rider leaves. Every customer of the round gets a text."""
    batch = await _hold_batch(session, batch_id)
    if batch.status != "planned":
        raise InvalidTransition
    if batch.rider_id is None:
        raise RiderNeeded
    stops = await _stops(session, batch.id)
    booked = await orders.list_booked(session, [stop.order_id for stop in stops])
    going = []
    for stop in stops:
        status = booked[stop.order_id].order.status
        if status is OrderStatus.CANCELLED:
            # Nothing in it could be packed, so there is nowhere to go.
            await session.delete(stop)
        elif status is OrderStatus.PACKED:
            going.append(stop)
        else:
            raise PackFirst
    for stop in going:
        order = await orders.send_out(session, actor=actor, order_id=stop.order_id)
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="out_for_delivery",
            event=order.id,
            order_number=order.order_number,
            cod_paise=booked[order.id].cod_due_paise,
            rider_id=str(batch.rider_id),
        )
    batch.status = "out"
    await slots.advance(session, batch.slot_id, "dispatched")
    audit.record(
        session,
        actor=actor,
        action="batch.dispatched",
        entity="delivery_batch",
        entity_id=batch.id,
        after={"stops": len(going)},
    )


async def current_round(session: AsyncSession, rider_id: UUID) -> DeliveryBatch | None:
    batch: DeliveryBatch | None = await session.scalar(
        select(DeliveryBatch)
        .where(DeliveryBatch.rider_id == rider_id, DeliveryBatch.status == "out")
        .order_by(DeliveryBatch.id.desc())
        .limit(1)
    )
    return batch


async def record_outcome(
    session: AsyncSession, *, actor: Actor, stop_id: UUID, outcome: RiderOutcomeIn | PaperOutcomeIn
) -> DeliveryStop:
    """What happened at one door: from the rider's phone, or by an admin from the paper sheet."""
    stop = await session.get(DeliveryStop, stop_id, with_for_update=True)
    if stop is None:
        raise NotFound
    batch = (
        await session.scalars(
            select(DeliveryBatch)
            .where(DeliveryBatch.id == stop.batch_id)
            .with_for_update(read=True)
        )
    ).one()
    by_rider = isinstance(outcome, RiderOutcomeIn)
    if by_rider:
        check_rider(batch, actor)
    if batch.status == "reconciled":
        raise RoundReconciled
    if batch.status != "out":
        raise InvalidTransition
    if stop.status != "pending":
        raise AlreadyRecorded

    has_failed = outcome.result == "failed"
    proof = await _check_proof(session, actor, outcome, needs_signature=not has_failed)
    booked = (await orders.list_booked(session, [stop.order_id]))[stop.order_id]
    order = booked.order
    if outcome.result == "failed":
        stop.status, stop.failure_reason = "failed", outcome.failure_reason
        stop.cod_due_paise = stop.cod_collected_paise = 0
        refunded = await orders.fail_delivery(session, actor=actor, order_id=order.id)
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="delivery_failed",
            event=order.id,
            order_number=order.order_number,
            refund_paise=refunded,
        )
    else:
        rejected = {line.item_id: line.rejected_qty for line in outcome.rejected}
        if sum(rejected.values()) >= sum(item.final_qty for item in order.items):
            raise NothingAccepted
        due = await orders.hand_over(session, actor=actor, order_id=order.id, rejected=rejected)
        collected = outcome.cod_collected_paise
        if collected > due:
            raise TooMuchCollected
        if collected < due and not outcome.cod_short_reason:
            raise ShortReasonRequired
        if due:
            await payments.settle_cod(session, order.id, was_collected=collected > 0)
        stop.status = "partially_delivered" if rejected else "delivered"
        stop.cod_due_paise, stop.cod_collected_paise = due, collected
        stop.cod_mode = outcome.cod_mode if collected else None
        stop.cod_short_reason = outcome.cod_short_reason if collected < due else None
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="delivered",
            event=order.id,
            order_number=order.order_number,
            collected_paise=collected,
        )
    stop.recorded_by_id = actor.user_id
    stop.client_recorded_at = outcome.recorded_at
    stop.recorded_at = utc_now()
    proof.stop_id = stop.id
    await _measure(session, proof, order.address_snapshot)
    session.add(proof)
    audit.record(
        session,
        actor=actor,
        action="stop.recorded",
        entity="delivery_stop",
        entity_id=stop.id,
        after={
            "status": stop.status,
            "cod_due_paise": stop.cod_due_paise,
            "cod_collected_paise": stop.cod_collected_paise,
            "on_paper": not by_rider,
        },
    )
    await session.flush()
    return stop


def check_rider(batch: DeliveryBatch, actor: Actor) -> None:
    if batch.rider_id != actor.user_id:
        raise InsufficientRole


async def mark_conflict(session: AsyncSession, stop_id: UUID) -> None:
    """A second, different outcome was refused. Undoes the attempt, then notes it for the admin."""
    await session.rollback()
    stop = await session.get(DeliveryStop, stop_id, with_for_update=True)
    if stop:
        stop.has_conflict = True
    await session.commit()


async def _check_proof(
    session: AsyncSession,
    actor: Actor,
    outcome: RiderOutcomeIn | PaperOutcomeIn,
    *,
    needs_signature: bool,
) -> ProofOfDelivery:
    setting = await app_settings.load(session)
    proof = ProofOfDelivery(
        signer_name=outcome.signer_name if needs_signature else None,
        is_on_paper=isinstance(outcome, PaperOutcomeIn),
        captured_at=outcome.recorded_at,
        delete_after=_keep_until(setting),
        needs_review=False,
    )
    if isinstance(outcome, PaperOutcomeIn):
        if needs_signature and not (outcome.has_paper_signature and outcome.signer_name):
            raise media.SignatureRequired
        return proof
    if needs_signature:
        if outcome.signature_id is None or not outcome.signer_name:
            raise media.SignatureRequired
        signature = await media.get_own(
            session, uploader_id=actor.user_id, asset_id=outcome.signature_id, kind="signature"
        )
        if await session.scalar(
            select(exists().where(ProofOfDelivery.signature_id == signature.id))
        ):
            raise SignatureReused
        proof.signature_id = signature.id
    if outcome.photo_id is None:
        raise PhotoRequired
    photo = await media.get_own(
        session, uploader_id=actor.user_id, asset_id=outcome.photo_id, kind="delivery_photo"
    )
    if await session.scalar(select(exists().where(ProofOfDelivery.photo_sha256 == photo.sha256))):
        raise PhotoReused
    proof.photo_id, proof.photo_sha256 = photo.id, photo.sha256
    if outcome.gps:
        proof.gps_lat, proof.gps_lng = outcome.gps.lat, outcome.gps.lng
        proof.gps_accuracy_m = outcome.gps.accuracy_m
    return proof


def _keep_until(setting: app_settings.AppSetting) -> datetime:
    # Thirty days a month is near enough for keeping a file.
    return utc_now() + timedelta(days=30 * setting.proof_retention_months)


async def _measure(session: AsyncSession, proof: ProofOfDelivery, address: dict[str, str]) -> None:
    """Asks an admin to look when a rider's photo has no position or a far one."""
    if proof.is_on_paper:
        return
    if proof.gps_lat is None or proof.gps_lng is None:
        proof.needs_review = True
        return
    village = await zones.position_of(
        session, pincode=address["pincode"], village_en=address["village_en"]
    )
    if village is None:
        return
    proof.distance_m = distance_m(
        (float(village[0]), float(village[1])), (float(proof.gps_lat), float(proof.gps_lng))
    )
    limit = (await app_settings.load(session)).location_mismatch_metres
    proof.needs_review = proof.distance_m > limit


async def view_proof(
    session: AsyncSession, *, actor: Actor, order_id: UUID
) -> tuple[DeliveryStop, ProofOfDelivery, UUID | None]:
    """The stop, its proof and its rider. Every look is written down."""
    row = (
        await session.execute(
            select(DeliveryStop, ProofOfDelivery, DeliveryBatch.rider_id)
            .join(ProofOfDelivery, ProofOfDelivery.stop_id == DeliveryStop.id)
            .join(DeliveryBatch, DeliveryBatch.id == DeliveryStop.batch_id)
            .where(DeliveryStop.order_id == order_id)
        )
    ).one_or_none()
    if row is None:
        raise NotFound
    stop, proof, rider_id = row
    audit.record(
        session,
        actor=actor,
        action="proof.viewed",
        entity="customer_order",
        entity_id=order_id,
    )
    return stop, proof, rider_id


async def add_manifest_photo(
    session: AsyncSession, *, actor: Actor, batch_id: UUID, photo_id: UUID
) -> None:
    batch = await get_batch(session, batch_id)
    if batch.status == "planned":
        raise InvalidTransition
    photo = await media.get_own(
        session, uploader_id=actor.user_id, asset_id=photo_id, kind="manifest_photo"
    )
    added = await session.scalar(
        insert(ManifestPhoto)
        .values(
            batch_id=batch.id,
            photo_id=photo.id,
            delete_after=_keep_until(await app_settings.load(session)),
        )
        .on_conflict_do_nothing()
        .returning(ManifestPhoto.id)
    )
    if added:
        audit.record(
            session,
            actor=actor,
            action="batch.manifest_photo_added",
            entity="delivery_batch",
            entity_id=batch.id,
        )


async def list_manifest_photos(session: AsyncSession, batch_id: UUID) -> Sequence[UUID]:
    return (
        await session.scalars(
            select(ManifestPhoto.photo_id)
            .where(ManifestPhoto.batch_id == batch_id)
            .order_by(ManifestPhoto.id)
        )
    ).all()


async def view_manifest_photos(
    session: AsyncSession, *, actor: Actor, batch_id: UUID
) -> Sequence[UUID]:
    """The photos of this round. Every look is written down."""
    batch = await get_batch(session, batch_id)
    audit.record(
        session,
        actor=actor,
        action="batch.manifest_photos_viewed",
        entity="delivery_batch",
        entity_id=batch.id,
    )
    return await list_manifest_photos(session, batch.id)


async def reconcile(
    session: AsyncSession,
    *,
    actor: Actor,
    batch_id: UUID,
    cash_paise: int,
    upi_paise: int,
    note: str | None,
) -> CodHandover:
    """The admin counts what the rider brought. The week is complete once every round is counted."""
    batch = await _hold_batch(session, batch_id)
    if batch.status != "out":
        raise InvalidTransition
    stops = await _stops(session, batch.id)
    if any(stop.status == "pending" for stop in stops):
        raise StopsLeft
    handover = CodHandover(
        batch_id=batch.id,
        expected_paise=sum(stop.cod_due_paise for stop in stops),
        cash_received_paise=cash_paise,
        upi_received_paise=upi_paise,
        received_by_id=actor.user_id,
        note=note,
    )
    if handover.variance_paise and not note:
        raise NoteRequired
    session.add(handover)
    batch.status = "reconciled"
    audit.record(
        session,
        actor=actor,
        action="batch.reconciled",
        entity="delivery_batch",
        entity_id=batch.id,
        after={
            "expected_paise": handover.expected_paise,
            "received_paise": cash_paise + upi_paise,
            "variance_paise": handover.variance_paise,
        },
    )
    if handover.variance_paise:
        log.error(
            "divimart.delivery.cod_variance",
            batch_id=str(batch.id),
            variance_paise=handover.variance_paise,
        )
    await session.flush()
    # Held, so that of two rounds counted at once the second sees the first.
    await slots.hold_slot(session, batch.slot_id, for_update=True)
    everyone = await orders.list_for_slot(session, batch.slot_id)
    still_open = any(found.order.status in _IN_A_ROUND for found in everyone)
    batches = await _batches(session, batch.slot_id)
    if not still_open and all(other.status == "reconciled" for other in batches):
        await slots.advance(session, batch.slot_id, "completed")
    return handover


async def delete_old_proofs(
    session: AsyncSession,
    storage: Storage,
    now: datetime,
    *,
    in_dispute: Collection[UUID] = (),
    limit: int = 1,
) -> int:
    """Takes away signatures, photos and positions once their time is up. The outcome stays.

    Orders `in_dispute` keep theirs until the complaint is settled. One proof per transaction, so a
    failure cannot bring back rows whose files are already gone.
    """
    proofs = (
        await session.scalars(
            select(ProofOfDelivery)
            .join(DeliveryStop, DeliveryStop.id == ProofOfDelivery.stop_id)
            .where(
                ProofOfDelivery.delete_after <= now,
                DeliveryStop.order_id.not_in(in_dispute),
                ProofOfDelivery.signature_id.is_not(None) | ProofOfDelivery.photo_id.is_not(None),
            )
            .order_by(ProofOfDelivery.delete_after)
            .limit(limit)
            .with_for_update(skip_locked=True, of=ProofOfDelivery)
        )
    ).all()
    for proof in proofs:
        pictures = [asset_id for asset_id in (proof.signature_id, proof.photo_id) if asset_id]
        proof.signature_id = proof.photo_id = None
        proof.signer_name = proof.gps_lat = proof.gps_lng = proof.gps_accuracy_m = None
        await session.flush()
        for asset_id in pictures:
            await media.delete_private(session, storage, asset_id)
    return len(proofs)


async def delete_old_manifest_photo(
    session: AsyncSession, storage: Storage, now: datetime, *, in_dispute: Collection[UUID] = ()
) -> bool:
    """One sheet whose time is up, unless an order on its round is `in_dispute`. False if none is
    left.
    """
    disputed = select(DeliveryStop.batch_id).where(DeliveryStop.order_id.in_(in_dispute))
    photo = await session.scalar(
        select(ManifestPhoto)
        .where(ManifestPhoto.delete_after <= now, ManifestPhoto.batch_id.not_in(disputed))
        .order_by(ManifestPhoto.delete_after)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if photo is None:
        return False
    await session.delete(photo)
    await session.flush()
    await media.delete_private(session, storage, photo.photo_id)
    return True


async def delete_unused_picture(session: AsyncSession, storage: Storage, now: datetime) -> bool:
    return await media.delete_unused(
        session,
        storage,
        kinds=("signature", "delivery_photo", "manifest_photo"),
        before=now - media.UNUSED_KEPT_FOR,
        used=[
            select(column).where(column.is_not(None))
            for column in (
                ProofOfDelivery.signature_id,
                ProofOfDelivery.photo_id,
                ManifestPhoto.photo_id,
            )
        ],
    )


async def _batches(session: AsyncSession, slot_id: UUID) -> Sequence[DeliveryBatch]:
    return (
        await session.scalars(
            select(DeliveryBatch)
            .where(DeliveryBatch.slot_id == slot_id)
            .order_by(DeliveryBatch.route_code)
            .execution_options(populate_existing=True)
        )
    ).all()


async def _stops(session: AsyncSession, batch_id: UUID) -> Sequence[DeliveryStop]:
    return (
        await session.scalars(
            select(DeliveryStop)
            .where(DeliveryStop.batch_id == batch_id)
            .order_by(DeliveryStop.sequence, DeliveryStop.id)
        )
    ).all()


async def _hold_batch(session: AsyncSession, batch_id: UUID) -> DeliveryBatch:
    batch = await session.get(DeliveryBatch, batch_id, with_for_update=True)
    if batch is None:
        raise NotFound
    return batch
