from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class DeliveryBatch(UUIDPk, Timestamps, Base):
    """One rider's round: every order of one route for one delivery day."""

    __tablename__ = "delivery_batch"
    __table_args__ = (
        UniqueConstraint("slot_id", "route_code"),
        Index("ix_delivery_batch_rider_id", "rider_id"),
        CheckConstraint("status IN ('planned','out','reconciled')", name="status"),
        CheckConstraint("status = 'planned' OR rider_id IS NOT NULL", name="rider"),
    )

    slot_id: Mapped[UUID] = mapped_column(ForeignKey("delivery_slot.id", ondelete="RESTRICT"))
    route_code: Mapped[str] = mapped_column(Text)
    rider_id: Mapped[UUID | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(Text, server_default="planned")


class DeliveryStop(UUIDPk, Timestamps, Base):
    __tablename__ = "delivery_stop"
    __table_args__ = (
        UniqueConstraint("batch_id", "sequence", deferrable=True, initially="DEFERRED"),
        Index("ix_delivery_stop_recorded_by_id", "recorded_by_id"),
        CheckConstraint(
            "status IN ('pending','delivered','partially_delivered','failed')", name="status"
        ),
        CheckConstraint("status <> 'failed' OR failure_reason IS NOT NULL", name="failure_reason"),
        CheckConstraint(
            "cod_due_paise >= 0 AND cod_collected_paise BETWEEN 0 AND cod_due_paise", name="cod"
        ),
        CheckConstraint("cod_mode IN ('cash','upi')", name="cod_mode"),
    )

    batch_id: Mapped[UUID] = mapped_column(ForeignKey("delivery_batch.id", ondelete="RESTRICT"))
    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("customer_order.id", ondelete="RESTRICT"), unique=True
    )
    sequence: Mapped[int]
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    failure_reason: Mapped[str | None] = mapped_column(Text)
    # What was to be collected for what the customer kept, fixed when the outcome is recorded.
    cod_due_paise: Mapped[int] = mapped_column(BigInteger, server_default="0")
    cod_collected_paise: Mapped[int] = mapped_column(BigInteger, server_default="0")
    cod_mode: Mapped[str | None] = mapped_column(Text)
    cod_short_reason: Mapped[str | None] = mapped_column(Text)
    # Someone else recorded a different outcome later. The first one stands until an admin looks.
    has_conflict: Mapped[bool] = mapped_column(server_default="false")
    recorded_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT")
    )
    client_recorded_at: Mapped[datetime | None]
    recorded_at: Mapped[datetime | None]


class ProofOfDelivery(UUIDPk, Timestamps, Base):
    """Personal data: seen only by admins, every view audited, pictures deleted in time."""

    __tablename__ = "proof_of_delivery"
    __table_args__ = (Index("ix_proof_of_delivery_delete_after", "delete_after"),)

    stop_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_stop.id", ondelete="RESTRICT"), unique=True
    )
    signer_name: Mapped[str | None] = mapped_column(Text)
    is_on_paper: Mapped[bool]
    signature_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("media_asset.id", ondelete="RESTRICT"), unique=True
    )
    photo_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("media_asset.id", ondelete="RESTRICT"), unique=True
    )
    photo_sha256: Mapped[str | None] = mapped_column(Text, unique=True)
    gps_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    gps_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    gps_accuracy_m: Mapped[int | None]
    # From the village, when its position is known.
    distance_m: Mapped[int | None]
    needs_review: Mapped[bool]
    captured_at: Mapped[datetime]
    delete_after: Mapped[datetime]


class ManifestPhoto(UUIDPk, Timestamps, Base):
    """The signed paper sheet of a round. It names every customer of that round, so it is as private
    as any other proof, and deleted in time too.
    """

    __tablename__ = "manifest_photo"
    __table_args__ = (
        Index("ix_manifest_photo_batch_id", "batch_id"),
        Index("ix_manifest_photo_delete_after", "delete_after"),
    )

    batch_id: Mapped[UUID] = mapped_column(ForeignKey("delivery_batch.id", ondelete="RESTRICT"))
    photo_id: Mapped[UUID] = mapped_column(
        ForeignKey("media_asset.id", ondelete="RESTRICT"), unique=True
    )
    delete_after: Mapped[datetime]


class CodHandover(UUIDPk, Timestamps, Base):
    """The money a rider brought back, against what the round should have brought."""

    __tablename__ = "cod_handover"
    __table_args__ = (
        Index("ix_cod_handover_received_by_id", "received_by_id"),
        CheckConstraint(
            "expected_paise >= 0 AND cash_received_paise >= 0 AND upi_received_paise >= 0",
            name="amounts",
        ),
        CheckConstraint(
            "cash_received_paise + upi_received_paise = expected_paise OR note IS NOT NULL",
            name="variance_note",
        ),
    )

    batch_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_batch.id", ondelete="RESTRICT"), unique=True
    )
    expected_paise: Mapped[int] = mapped_column(BigInteger)
    cash_received_paise: Mapped[int] = mapped_column(BigInteger)
    upi_received_paise: Mapped[int] = mapped_column(BigInteger)
    received_by_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    note: Mapped[str | None] = mapped_column(Text)

    @property
    def variance_paise(self) -> int:
        return self.cash_received_paise + self.upi_received_paise - self.expected_paise
