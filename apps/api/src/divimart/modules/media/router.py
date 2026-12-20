from typing import cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from divimart.core.db_types import Role
from divimart.core.deps import ActorDep, SessionDep, require_roles
from divimart.integrations.storage import Storage
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.media import service
from divimart.modules.media.domain import MAX_UPLOAD_BYTES, PictureRefused
from divimart.modules.media.schemas import MediaOut

router = APIRouter(
    prefix="/media",
    tags=["media"],
    dependencies=[Depends(require_roles(Role.CUSTOMER, Role.ADMIN, Role.DELIVERY))],
)


@router.put(
    "/uploads/{asset_id}",
    dependencies=[ACTIVE_ACCOUNT],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_picture(
    request: Request,
    session: SessionDep,
    actor: ActorDep,
    asset_id: UUID,
    kind: service.MediaKind,
) -> MediaOut:
    """The picture itself as the body. The phone chooses the id, so it can safely send it again."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_UPLOAD_BYTES:
            raise PictureRefused
    asset = await service.save_picture(
        session,
        cast(Storage, request.app.state.storage),
        actor=actor,
        asset_id=asset_id,
        kind=kind,
        raw=bytes(body),
    )
    await session.commit()
    return MediaOut(id=asset.id, width=asset.width, height=asset.height)
