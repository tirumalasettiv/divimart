from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request

from divimart.core import idempotency
from divimart.core.deps import ADMIN, ActorDep, IdempotencyKey, SessionDep
from divimart.core.types import Page
from divimart.integrations.storage import Storage
from divimart.modules.admin.schemas import PictureLinkOut
from divimart.modules.complaints import service
from divimart.modules.complaints.schemas import AdminComplaintOut, ResolveIn
from divimart.modules.media import service as media

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/complaints")
async def list_complaints(
    session: SessionDep,
    is_open: bool = True,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[AdminComplaintOut]:
    found, next_cursor = await service.list_all(
        session, is_open=is_open, cursor=cursor, limit=limit
    )
    return Page(
        items=[complaint_out(complaint) for complaint in found],
        next_cursor=str(next_cursor) if next_cursor else None,
    )


@router.post("/complaints/{complaint_id}/resolve")
async def resolve_complaint(
    session: SessionDep,
    actor: ActorDep,
    key: IdempotencyKey,
    complaint_id: UUID,
    body: ResolveIn,
) -> AdminComplaintOut:
    async def work() -> AdminComplaintOut:
        return complaint_out(
            await service.resolve(session, actor=actor, complaint_id=complaint_id, body=body)
        )

    resolved = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation=f"resolve_complaint:{complaint_id}",
        request=body,
        response_model=AdminComplaintOut,
        work=work,
    )
    await session.commit()
    return resolved


@router.post("/complaints/{complaint_id}/view-photo")
async def view_complaint_photo(
    request: Request, session: SessionDep, actor: ActorDep, complaint_id: UUID
) -> PictureLinkOut:
    """A link that opens the photo for five minutes. Every look is recorded."""
    photo_id = await service.view_photo(session, actor=actor, complaint_id=complaint_id)
    await session.commit()
    storage = cast(Storage, request.app.state.storage)
    return PictureLinkOut(url=media.private_link(storage, photo_id))


def complaint_out(found: service.FoundComplaint) -> AdminComplaintOut:
    line = found.line
    address = line.order.address_snapshot
    return AdminComplaintOut(
        complaint=found.out(),
        order_number=line.order.order_number,
        recipient_name=address["recipient_name"],
        village_en=address["village_en"],
        village_te=address["village_te"],
        pack_label_en=line.item.pack_label_en,
        pack_label_te=line.item.pack_label_te,
        qty=line.item.final_qty,
        line_total_paise=line.total_paise,
        is_prepaid=line.is_prepaid,
    )
