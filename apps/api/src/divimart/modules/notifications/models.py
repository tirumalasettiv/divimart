from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class Notification(UUIDPk, Timestamps, Base):
    """A text message to a customer. The key says which event it is about, so it goes out once."""

    __tablename__ = "notification"
    __table_args__ = (Index("ix_notification_user_id", "user_id"),)

    dedupe_key: Mapped[str] = mapped_column(Text, unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    template: Mapped[str] = mapped_column(Text)
    values: Mapped[dict[str, Any]] = mapped_column(JSONB)
    sent_at: Mapped[datetime | None]


class OtpHour(UUIDPk, Timestamps, Base):
    """How many codes were sent in one hour, kept for a week. No numbers, only the count."""

    __tablename__ = "otp_hour"
    __table_args__ = (CheckConstraint("sent_count > 0", name="sent_count"),)

    hour_at: Mapped[datetime] = mapped_column(unique=True)
    sent_count: Mapped[int]
