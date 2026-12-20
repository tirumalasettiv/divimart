from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from divimart.core.db import Base, Timestamps, UUIDPk


class StandingOrder(UUIDPk, Timestamps, Base):
    """The basket a customer wants every week. One per customer."""

    __tablename__ = "standing_order"
    __table_args__ = (
        Index("ix_standing_order_address_id", "address_id"),
        Index("ix_standing_order_last_slot_id", "last_slot_id"),
        CheckConstraint("last_result IN ('placed','skipped','failed')", name="last_result"),
        CheckConstraint("(last_slot_id IS NULL) = (last_result IS NULL)", name="last"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT"), unique=True
    )
    address_id: Mapped[UUID] = mapped_column(ForeignKey("address.id", ondelete="RESTRICT"))
    pay_all_online: Mapped[bool]
    # The newest delivery this basket is finished with, and how. Any other one is still to come.
    last_slot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_slot.id", ondelete="RESTRICT")
    )
    last_result: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["StandingOrderItem"]] = relationship(
        lazy="raise", order_by="StandingOrderItem.id", viewonly=True
    )


class StandingOrderItem(UUIDPk, Timestamps, Base):
    __tablename__ = "standing_order_item"
    __table_args__ = (
        UniqueConstraint("standing_order_id", "variant_id"),
        Index("ix_standing_order_item_variant_id", "variant_id"),
        CheckConstraint("qty BETWEEN 1 AND 20", name="qty"),
    )

    standing_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("standing_order.id", ondelete="RESTRICT")
    )
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variant.id", ondelete="RESTRICT"))
    qty: Mapped[int]
