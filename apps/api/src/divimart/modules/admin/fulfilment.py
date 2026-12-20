from collections import Counter
from typing import cast
from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import audit, idempotency
from divimart.core.deps import ADMIN, ActorDep, IdempotencyKey, SessionDep
from divimart.core.logging import mask_mobile
from divimart.integrations.storage import Storage
from divimart.modules.admin.complaints import complaint_out
from divimart.modules.admin.schemas import (
    BatchOut,
    BatchUpdate,
    FulfilmentOut,
    HandoverIn,
    HandoverOut,
    ManifestPhotoIn,
    PackedOut,
    PackingSlipOut,
    PackingSlipsOut,
    PickLineOut,
    PickListOut,
    PictureLinkOut,
    RiderOut,
    ShortItemsIn,
    SlotStatus,
    StatusCountOut,
    SubstituteOut,
)
from divimart.modules.auth import service as auth
from divimart.modules.complaints import service as complaints
from divimart.modules.customers import service as customers
from divimart.modules.delivery import service as delivery
from divimart.modules.delivery.models import CodHandover, DeliveryBatch
from divimart.modules.delivery.rounds import round_out
from divimart.modules.delivery.router import save_outcome
from divimart.modules.delivery.schemas import (
    BatchStatus,
    PaperOutcomeIn,
    ProofOut,
    RoundOut,
    StopResultOut,
    StopStatus,
)
from divimart.modules.media import service as media
from divimart.modules.orders import service as orders
from divimart.modules.orders.router import order_out
from divimart.modules.slots import service as slots

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/slots/{slot_id}/fulfilment")
async def get_fulfilment(session: SessionDep, slot_id: UUID) -> FulfilmentOut:
    slot = await slots.find_slot(session, slot_id)
    booked = await orders.list_for_slot(session, slot_id)
    batches = [
        await _batch_out(session, batch) for batch in await delivery.list_batches(session, slot_id)
    ]
    return FulfilmentOut(
        slot_id=slot.id,
        delivery_date=slot.delivery_date,
        slot_status=cast(SlotStatus, slot.status),
        order_counts=[
            StatusCountOut(status=status, count=count)
            for status, count in sorted(Counter(found.order.status for found in booked).items())
        ],
        unassigned_count=await delivery.count_unassigned(session, booked),
        batches=batches,
    )


@router.get("/slots/{slot_id}/pick-list")
async def get_pick_list(session: SessionDep, slot_id: UUID) -> PickListOut:
    slot = await slots.find_slot(session, slot_id)
    return PickListOut(
        delivery_date=slot.delivery_date,
        is_final=slot.status not in ("scheduled", "open"),
        lines=[
            PickLineOut(
                variant_id=line.variant_id,
                name_en=line.name_en,
                name_te=line.name_te,
                pack_label_en=line.pack_label_en,
                pack_label_te=line.pack_label_te,
                qty=line.qty,
            )
            for line in await orders.pick_list(session, slot_id)
        ],
    )


@router.get("/slots/{slot_id}/packing-slips")
async def list_packing_slips(session: SessionDep, slot_id: UUID) -> PackingSlipsOut:
    slot = await slots.find_slot(session, slot_id)
    booked = await orders.list_for_slot(session, slot_id)
    flagged = await customers.flagged_among(session, {found.order.user_id for found in booked})
    return PackingSlipsOut(
        delivery_date=slot.delivery_date,
        is_final=slot.status not in ("scheduled", "open"),
        slips=[
            PackingSlipOut(
                order=order_out(found),
                payment_state=found.payment_state,
                is_cod_defaulter=found.order.user_id in flagged,
            )
            for found in booked
        ],
        replacements=[
            complaint_out(found) for found in await complaints.list_replacements(session, slot_id)
        ],
    )


@router.post("/orders/{order_id}/short-items", status_code=204)
async def mark_items_short(
    session: SessionDep, actor: ActorDep, order_id: UUID, body: ShortItemsIn
) -> None:
    """Says how many could be packed. Asking twice is refused, because the second is not fewer."""
    await orders.mark_short(
        session,
        actor=actor,
        order_id=order_id,
        packed={line.item_id: line.packed_qty for line in body.items},
        substitutes={
            line.item_id: line.substitute_variant_id
            for line in body.items
            if line.substitute_variant_id
        },
    )
    await session.commit()


@router.get("/orders/{order_id}/items/{item_id}/substitutes")
async def list_substitutes(
    session: SessionDep, order_id: UUID, item_id: UUID
) -> list[SubstituteOut]:
    """Similar items in stock. Empty if the customer asked for a refund instead."""
    return [
        SubstituteOut(
            variant_id=found.variant_id,
            name_en=found.name_en,
            name_te=found.name_te,
            pack_label_en=found.pack_label_en,
            pack_label_te=found.pack_label_te,
            price_paise=found.price_paise,
            available_qty=found.available_qty,
        )
        for found in await orders.list_substitutes(session, order_id, item_id)
    ]


@router.post("/orders/{order_id}/pack", status_code=204)
async def pack_order(session: SessionDep, actor: ActorDep, order_id: UUID) -> None:
    await orders.pack(session, actor=actor, order_id=order_id)
    await session.commit()


@router.post("/slots/{slot_id}/pack")
async def pack_all_orders(session: SessionDep, actor: ActorDep, slot_id: UUID) -> PackedOut:
    """Marks every order that is still waiting as packed. Mark short items first."""
    count = await orders.pack_all(session, actor=actor, slot_id=slot_id)
    await session.commit()
    return PackedOut(packed_count=count)


@router.get("/riders")
async def list_riders(session: SessionDep) -> list[RiderOut]:
    return [
        RiderOut(id=rider.user_id, name=rider.name, mobile_masked=mask_mobile(rider.mobile))
        for rider in await auth.list_riders(session)
    ]


@router.post("/slots/{slot_id}/batches", status_code=204)
async def build_batches(session: SessionDep, actor: ActorDep, slot_id: UUID) -> None:
    await delivery.build_batches(session, actor=actor, slot_id=slot_id)
    await session.commit()


@router.patch("/batches/{batch_id}", status_code=204)
async def update_batch(
    session: SessionDep, actor: ActorDep, batch_id: UUID, body: BatchUpdate
) -> None:
    await delivery.assign_rider(session, actor=actor, batch_id=batch_id, rider_id=body.rider_id)
    await session.commit()


@router.post("/batches/{batch_id}/dispatch", status_code=204)
async def dispatch_batch(session: SessionDep, actor: ActorDep, batch_id: UUID) -> None:
    await delivery.dispatch(session, actor=actor, batch_id=batch_id)
    await session.commit()


@router.post("/batches/{batch_id}/manifest")
async def open_manifest(session: SessionDep, actor: ActorDep, batch_id: UUID) -> RoundOut:
    """The sheet to print. It holds full phone numbers, so opening it is recorded."""
    batch = await delivery.get_batch(session, batch_id)
    audit.record(
        session,
        actor=actor,
        action="batch.manifest_opened",
        entity="delivery_batch",
        entity_id=batch.id,
    )
    sheet = await round_out(session, batch)
    await session.commit()
    return sheet


@router.post("/batches/{batch_id}/manifest-photos", status_code=204)
async def add_manifest_photo(
    session: SessionDep, actor: ActorDep, batch_id: UUID, body: ManifestPhotoIn
) -> None:
    """A photo of the signed sheet that came back. Adding the same one again changes nothing."""
    await delivery.add_manifest_photo(
        session, actor=actor, batch_id=batch_id, photo_id=body.photo_id
    )
    await session.commit()


@router.post("/batches/{batch_id}/view-manifest-photos")
async def view_manifest_photos(
    request: Request, session: SessionDep, actor: ActorDep, batch_id: UUID
) -> list[PictureLinkOut]:
    """Links that open the photos for five minutes. Every look is recorded."""
    storage = cast(Storage, request.app.state.storage)
    photo_ids = await delivery.view_manifest_photos(session, actor=actor, batch_id=batch_id)
    await session.commit()
    return [PictureLinkOut(url=media.private_link(storage, photo_id)) for photo_id in photo_ids]


@router.post("/stops/{stop_id}/outcome")
async def record_paper_outcome(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, stop_id: UUID, body: PaperOutcomeIn
) -> StopResultOut:
    return await save_outcome(session, actor, key, stop_id, body)


@router.post("/batches/{batch_id}/reconciliation", status_code=201)
async def reconcile_batch(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, batch_id: UUID, body: HandoverIn
) -> HandoverOut:
    async def work() -> HandoverOut:
        handover = await delivery.reconcile(
            session,
            actor=actor,
            batch_id=batch_id,
            cash_paise=body.cash_received_paise,
            upi_paise=body.upi_received_paise,
            note=body.note,
        )
        return _handover_out(handover)

    handover = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation=f"reconcile_batch:{batch_id}",
        request=body,
        response_model=HandoverOut,
        work=work,
    )
    await session.commit()
    return handover


@router.post("/orders/{order_id}/view-proof")
async def view_proof(
    request: Request, session: SessionDep, actor: ActorDep, order_id: UUID
) -> ProofOut:
    """Links that open the signature and photo for five minutes. Every look is recorded."""
    storage = cast(Storage, request.app.state.storage)
    stop, proof, rider_id = await delivery.view_proof(session, actor=actor, order_id=order_id)
    names = await auth.staff_names(session, [rider_id])
    await session.commit()

    def link(asset_id: UUID | None) -> str | None:
        return media.private_link(storage, asset_id) if asset_id else None

    return ProofOut(
        status=cast(StopStatus, stop.status),
        signer_name=proof.signer_name,
        is_on_paper=proof.is_on_paper,
        signature_url=link(proof.signature_id),
        photo_url=link(proof.photo_id),
        gps_lat=proof.gps_lat,
        gps_lng=proof.gps_lng,
        gps_accuracy_m=proof.gps_accuracy_m,
        distance_m=proof.distance_m,
        needs_review=proof.needs_review,
        captured_at=proof.captured_at,
        received_at=proof.created_at,
        rider_name=names.get(rider_id) if rider_id else None,
    )


async def _batch_out(session: AsyncSession, batch: DeliveryBatch) -> BatchOut:
    shown = await round_out(session, batch)
    stops = await delivery.get_stops(session, batch.id)
    handover = await delivery.get_handover(session, batch.id)
    collected: Counter[str] = Counter()
    for stop in stops:
        if stop.cod_mode:
            collected[stop.cod_mode] += stop.cod_collected_paise
    return BatchOut(
        id=batch.id,
        route_code=batch.route_code,
        status=cast(BatchStatus, batch.status),
        rider_id=batch.rider_id,
        rider_name=shown.rider_name,
        stop_count=len(stops),
        pending_count=sum(stop.status == "pending" for stop in stops),
        failed_count=sum(stop.status == "failed" for stop in stops),
        conflict_count=sum(stop.has_conflict for stop in stops),
        manifest_photo_count=len(await delivery.list_manifest_photos(session, batch.id)),
        cod_due_paise=shown.cod_due_paise,
        cash_collected_paise=collected["cash"],
        upi_collected_paise=collected["upi"],
        handover=_handover_out(handover) if handover else None,
    )


def _handover_out(handover: CodHandover) -> HandoverOut:
    return HandoverOut(
        expected_paise=handover.expected_paise,
        cash_received_paise=handover.cash_received_paise,
        upi_received_paise=handover.upi_received_paise,
        variance_paise=handover.variance_paise,
        note=handover.note,
    )
