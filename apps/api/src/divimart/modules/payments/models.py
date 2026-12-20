from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk
from divimart.core.db_types import PaymentMethod, PaymentMethodType


class Payment(UUIDPk, Timestamps, Base):
    """Up to two per order: the online part and the cash part."""

    __tablename__ = "payment"
    __table_args__ = (
        UniqueConstraint("order_id", "method"),
        CheckConstraint(
            "status IN ('created','captured','failed',"
            "'cod_pending','cod_collected','cod_failed','cod_voided')",
            name="status",
        ),
        CheckConstraint("amount_paise > 0", name="amount_paise"),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("customer_order.id", ondelete="RESTRICT"))
    method: Mapped[PaymentMethod] = mapped_column(PaymentMethodType)
    status: Mapped[str] = mapped_column(Text)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    razorpay_order_id: Mapped[str | None] = mapped_column(Text, unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(Text, unique=True)
    captured_at: Mapped[datetime | None]


class Refund(UUIDPk, Timestamps, Base):
    """Money going back to where an online payment came from."""

    __tablename__ = "refund"
    __table_args__ = (
        Index("ix_refund_payment_id", "payment_id"),
        Index("ix_refund_requested_by_id", "requested_by_id"),
        CheckConstraint("amount_paise > 0", name="amount_paise"),
        CheckConstraint(
            "reason IN ('short_item','door_rejection','complaint','cancellation',"
            "'failed_delivery','late_payment','goodwill')",
            name="reason",
        ),
        CheckConstraint("status IN ('requested','processing','processed','failed')", name="status"),
    )

    payment_id: Mapped[UUID] = mapped_column(ForeignKey("payment.id", ondelete="RESTRICT"))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="requested")
    attempts: Mapped[int] = mapped_column(server_default="1")
    razorpay_refund_id: Mapped[str | None] = mapped_column(Text, unique=True)
    # Empty when the system refunded by itself, such as after a late payment.
    requested_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT")
    )
    processed_at: Mapped[datetime | None]


class WebhookEvent(UUIDPk, Timestamps, Base):
    __tablename__ = "webhook_event"
    __table_args__ = (
        UniqueConstraint("provider", "event_id"),
        CheckConstraint("provider IN ('razorpay','msg91')", name="provider"),
    )

    provider: Mapped[str] = mapped_column(Text)
    event_id: Mapped[str] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    processed_at: Mapped[datetime | None]
