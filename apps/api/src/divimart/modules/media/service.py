import asyncio
import hashlib
from collections.abc import Collection, Sequence
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import Select, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.db_types import Role
from divimart.core.errors import ApiError, InsufficientRole, NotFound
from divimart.core.security import Actor
from divimart.integrations.storage import Storage
from divimart.modules.media import domain
from divimart.modules.media.models import MediaAsset

type MediaKind = Literal[
    "product", "signature", "delivery_photo", "complaint_photo", "manifest_photo"
]

_LINK_SECONDS = 300
# A rider without signal sends the outcome long after the pictures were taken, but not this long.
UNUSED_KEPT_FOR = timedelta(days=7)
_MAY_UPLOAD: dict[MediaKind, Role] = {
    "product": Role.ADMIN,
    "signature": Role.DELIVERY,
    "delivery_photo": Role.DELIVERY,
    "complaint_photo": Role.CUSTOMER,
    "manifest_photo": Role.ADMIN,
}


class SignatureRequired(ApiError):
    status, code = 422, "signature_required"
    title_en = "Please ask the customer to sign."
    title_te = "దయచేసి కస్టమర్ సంతకం తీసుకోండి."


async def save_picture(
    session: AsyncSession,
    storage: Storage,
    *,
    actor: Actor,
    asset_id: UUID,
    kind: MediaKind,
    raw: bytes,
) -> MediaAsset:
    """Stores it without its camera data. The same id sent again returns the first one."""
    if actor.role is not _MAY_UPLOAD[kind]:
        raise InsufficientRole
    known = await session.get(MediaAsset, asset_id)
    if known:
        if known.uploader_id != actor.user_id or known.kind != kind:
            raise NotFound
        return known
    if kind == "signature" and await asyncio.to_thread(domain.is_blank_signature, raw):
        raise SignatureRequired
    if kind == "product":
        pictures = await asyncio.to_thread(domain.product_pictures, raw)
        for width, picture in pictures.items():
            key = product_key(asset_id, width)
            await storage.put("public", key, picture.body, "image/webp")
        biggest = pictures[max(pictures)]
    else:
        biggest = await asyncio.to_thread(domain.private_picture, raw)
        await storage.put("private", _private_key(asset_id), biggest.body, "image/webp")
    asset = MediaAsset(
        id=asset_id,
        kind=kind,
        uploader_id=actor.user_id,
        sha256=hashlib.sha256(raw).hexdigest(),
        width=biggest.width,
        height=biggest.height,
    )
    session.add(asset)
    await session.flush()
    return asset


def product_key(asset_id: UUID, width: int) -> str:
    return f"products/{asset_id}-{width}.webp"


def _private_key(asset_id: UUID) -> str:
    return f"{asset_id}.webp"


async def get_own(
    session: AsyncSession, *, uploader_id: UUID, asset_id: UUID, kind: MediaKind
) -> MediaAsset:
    asset = await session.get(MediaAsset, asset_id)
    if asset is None or asset.uploader_id != uploader_id or asset.kind != kind:
        raise NotFound
    return asset


async def check_product_picture(session: AsyncSession, asset_id: UUID) -> None:
    asset = await session.get(MediaAsset, asset_id)
    if asset is None or asset.kind != "product":
        raise NotFound


def private_link(storage: Storage, asset_id: UUID) -> str:
    """Opens the picture for five minutes. The caller writes the audit entry."""
    return storage.private_link(_private_key(asset_id), seconds=_LINK_SECONDS)


async def delete_private(session: AsyncSession, storage: Storage, asset_id: UUID) -> None:
    await storage.delete("private", _private_key(asset_id))
    await session.execute(delete(MediaAsset).where(MediaAsset.id == asset_id))


async def delete_unused(
    session: AsyncSession,
    storage: Storage,
    *,
    kinds: Collection[MediaKind],
    before: datetime,
    used: Sequence[Select[UUID | None]],
) -> bool:
    """One picture that was sent but never attached to anything, as when the connection broke in
    between. `used` finds the attached ones in the tables of the calling module.
    """
    asset_id = await session.scalar(
        select(MediaAsset.id)
        .where(
            MediaAsset.kind.in_(kinds),
            MediaAsset.created_at < before,
            *(MediaAsset.id.not_in(ids) for ids in used),
        )
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if asset_id is None:
        return False
    await delete_private(session, storage, asset_id)
    return True
