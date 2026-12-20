from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class CustomerProfile(Timestamps, Base):
    __tablename__ = "customer_profile"
    __table_args__ = (
        CheckConstraint(
            "substitution_default IN ('replace_similar','refund')", name="substitution_default"
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT"), primary_key=True
    )
    consent_version: Mapped[str] = mapped_column(Text)
    consented_at: Mapped[datetime]
    # Set only by an admin (P1-CUS-02) and never sent to the customer.
    cod_defaulter: Mapped[bool] = mapped_column(server_default="false")
    substitution_default: Mapped[str] = mapped_column(Text, server_default="refund")


class Address(UUIDPk, Timestamps, Base):
    __tablename__ = "address"
    __table_args__ = (
        Index("ix_address_service_area_id", "service_area_id"),
        Index("ix_address_user_id", "user_id"),
        Index(
            "uq_address_default",
            "user_id",
            unique=True,
            postgresql_where=text("is_default AND deleted_at IS NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    service_area_id: Mapped[UUID] = mapped_column(
        ForeignKey("service_area.id", ondelete="RESTRICT")
    )
    recipient_name: Mapped[str] = mapped_column(Text)
    recipient_mobile_e164: Mapped[str] = mapped_column(Text)
    line1: Mapped[str] = mapped_column(Text)
    landmark: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(server_default="false")
    deleted_at: Mapped[datetime | None]


class CodFlagEvent(UUIDPk, Timestamps, Base):
    """Every time an admin set or cleared the COD defaulter flag, added to and never edited."""

    __tablename__ = "cod_flag_event"
    __table_args__ = (
        Index("ix_cod_flag_event_user_id", "user_id"),
        Index("ix_cod_flag_event_actor_id", "actor_id"),
        CheckConstraint("btrim(reason) <> ''", name="reason"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    is_flagged: Mapped[bool]
    reason: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
