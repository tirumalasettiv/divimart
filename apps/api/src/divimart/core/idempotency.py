"""A money or stock write happens once per `Idempotency-Key`, however often it is sent.

The key is saved in the same transaction as the write. A second request with the same key waits for
the first to finish, then gets its stored answer. If the first one fails, its key is rolled back
with it and the customer can try again.
"""

import hashlib
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Index, Text, UniqueConstraint, delete, select, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk
from divimart.core.errors import IdempotencyKeyReused

_KEPT_FOR = timedelta(hours=24)


class StoredResponse(UUIDPk, Timestamps, Base):
    __tablename__ = "idempotency_key"
    __table_args__ = (
        UniqueConstraint("user_id", "key"),
        Index("ix_idempotency_key_expires_at", "expires_at"),
    )

    user_id: Mapped[UUID]
    key: Mapped[UUID]
    request_hash: Mapped[str] = mapped_column(Text)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    expires_at: Mapped[datetime]


async def run_once[T: BaseModel](
    session: AsyncSession,
    *,
    user_id: UUID,
    key: UUID,
    operation: str,
    request: BaseModel | None,
    response_model: type[T],
    work: Callable[[], Awaitable[T]],
) -> T:
    """Never commits: the router does, once, after this returns."""
    request_hash = hashlib.sha256(
        f"{operation}\n{request.model_dump_json() if request else ''}".encode()
    ).hexdigest()
    mine = (StoredResponse.user_id == user_id) & (StoredResponse.key == key)
    now = datetime.now(UTC)
    await session.execute(delete(StoredResponse).where(mine, StoredResponse.expires_at <= now))
    claimed = await session.scalar(
        insert(StoredResponse)
        .values(user_id=user_id, key=key, request_hash=request_hash, expires_at=now + _KEPT_FOR)
        .on_conflict_do_nothing()
        .returning(StoredResponse.id)
    )
    if claimed is None:
        stored = (await session.scalars(select(StoredResponse).where(mine))).one()
        if stored.request_hash != request_hash:
            raise IdempotencyKeyReused
        return response_model.model_validate(stored.response)

    result = await work()
    await session.execute(
        update(StoredResponse)
        .where(StoredResponse.id == claimed)
        .values(response=result.model_dump(mode="json"))
    )
    return result


async def delete_expired(session: AsyncSession) -> None:
    await session.execute(
        delete(StoredResponse).where(StoredResponse.expires_at <= datetime.now(UTC))
    )


async def forget_user(session: AsyncSession, user_id: UUID) -> None:
    """Stored answers hold names and addresses."""
    await session.execute(delete(StoredResponse).where(StoredResponse.user_id == user_id))
