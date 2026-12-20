"""The audit log: who changed what. Rows are only ever added; the app's database role cannot change
or delete them. Never commits, so a change and its audit row are saved together or not at all.
"""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import Index, Text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk
from divimart.core.db_types import Role, RoleType
from divimart.core.logging import redact_fields
from divimart.core.request_context import current_request
from divimart.core.security import Actor


class AuditLog(UUIDPk, Timestamps, Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_entity", "entity", "entity_id"),)

    # No foreign key: an audit row must outlive whatever it describes.
    actor_id: Mapped[UUID | None]
    actor_role: Mapped[Role | None] = mapped_column(RoleType)
    action: Mapped[str] = mapped_column(Text)
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[UUID | None]
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Empty when the system acted by itself.
    request_id: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(INET)


def record(
    session: AsyncSession,
    *,
    actor: Actor | None,
    action: str,
    entity: str,
    entity_id: UUID | None,
    before: Mapping[str, Any] | None = None,
    after: Mapping[str, Any] | None = None,
) -> None:
    """`actor` is None when the system acted by itself, such as the cutoff job."""
    request = current_request.get()
    session.add(
        AuditLog(
            actor_id=actor.user_id if actor else None,
            actor_role=actor.role if actor else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            before=redact_fields(before) if before is not None else None,
            after=redact_fields(after) if after is not None else None,
            request_id=request.request_id if request else None,
            ip=request.ip if request else None,
        )
    )
