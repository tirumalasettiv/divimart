from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, Date, Index, Text, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class DeliverySlot(UUIDPk, Timestamps, Base):
    __tablename__ = "delivery_slot"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled','open','closed','dispatched','completed')", name="status"
        ),
        Index(
            "uq_delivery_slot_one_open",
            text("(true)"),
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
    )

    week_start: Mapped[date] = mapped_column(unique=True)
    cutoff_at: Mapped[datetime]
    delivery_date: Mapped[date]
    status: Mapped[str] = mapped_column(Text)
    closed_at: Mapped[datetime | None]


class ScheduleSetting(UUIDPk, Timestamps, Base):
    """One row: the weekly rhythm in India time. Weekdays count from Monday = 0."""

    __tablename__ = "schedule_setting"
    __table_args__ = (
        Index("uq_schedule_setting_one_row", text("(true)"), unique=True),
        CheckConstraint(
            "cutoff_weekday >= 0 AND cutoff_weekday < delivery_weekday AND delivery_weekday <= 6",
            name="weekdays",
        ),
    )

    cutoff_weekday: Mapped[int]
    cutoff_time: Mapped[time]
    delivery_weekday: Mapped[int]
    holidays: Mapped[list[date]] = mapped_column(ARRAY(Date), server_default="{}")
