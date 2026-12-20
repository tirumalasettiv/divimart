from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class Complaint(UUIDPk, Timestamps, Base):
    """One per delivered line, with a photo, made within a day of the delivery."""

    __tablename__ = "complaint"
    __table_args__ = (
        Index("ix_complaint_user_id", "user_id"),
        Index("ix_complaint_photo_id", "photo_id"),
        Index("ix_complaint_replacement_slot_id", "replacement_slot_id"),
        Index("ix_complaint_resolved_by_id", "resolved_by_id"),
        CheckConstraint(
            "reason IN ('damaged','spoiled','wrong_item','missing','other')", name="reason"
        ),
        CheckConstraint(
            "status IN ('open','refunded','cash_refunded','replaced','rejected')", name="status"
        ),
        CheckConstraint("refund_paise >= 0", name="refund_paise"),
        CheckConstraint("(status = 'open') = (resolved_at IS NULL)", name="resolved"),
    )

    order_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("order_item.id", ondelete="RESTRICT"), unique=True
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    reason: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    # Empty once its time is up. The time is set when the complaint is answered.
    photo_id: Mapped[UUID | None] = mapped_column(ForeignKey("media_asset.id", ondelete="RESTRICT"))
    delete_photo_after: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(Text, server_default="open")
    refund_paise: Mapped[int] = mapped_column(BigInteger, server_default="0")
    # The delivery that will bring the replacement.
    replacement_slot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_slot.id", ondelete="RESTRICT")
    )
    # Shown to the customer.
    answer: Mapped[str | None] = mapped_column(Text)
    resolved_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT")
    )
    resolved_at: Mapped[datetime | None]
