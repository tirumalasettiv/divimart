from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Sequence, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from divimart.core.db import Base, Timestamps, UUIDPk
from divimart.core.db_types import OrderStatus, OrderStatusType

order_number_seq = Sequence("order_number_seq", metadata=Base.metadata)


class CustomerOrder(UUIDPk, Timestamps, Base):
    __tablename__ = "customer_order"
    __table_args__ = (
        Index("ix_customer_order_user_id", "user_id"),
        Index("ix_customer_order_placed_by_staff_id", "placed_by_staff_id"),
        Index("ix_customer_order_slot_status", "slot_id", "status"),
        CheckConstraint(
            "subtotal_paise >= 0 AND delivery_fee_paise >= 0 "
            "AND online_payable_paise >= 0 AND cod_payable_paise >= 0",
            name="amounts",
        ),
        CheckConstraint("total_paise = subtotal_paise + delivery_fee_paise", name="total_matches"),
        CheckConstraint(
            "online_payable_paise + cod_payable_paise = total_paise", name="split_matches"
        ),
    )

    order_number: Mapped[str] = mapped_column(Text, unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    slot_id: Mapped[UUID] = mapped_column(ForeignKey("delivery_slot.id", ondelete="RESTRICT"))
    status: Mapped[OrderStatus] = mapped_column(OrderStatusType)
    pay_all_online: Mapped[bool]
    # What the address said when the order was placed, whatever happens to it later.
    address_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    subtotal_paise: Mapped[int] = mapped_column(BigInteger)
    delivery_fee_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    online_payable_paise: Mapped[int] = mapped_column(BigInteger)
    cod_payable_paise: Mapped[int] = mapped_column(BigInteger)
    payment_expires_at: Mapped[datetime | None]
    # The admin who took this order over the phone.
    placed_by_staff_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT")
    )

    items: Mapped[list["OrderItem"]] = relationship(lazy="raise", order_by="OrderItem.id")


class OrderItem(UUIDPk, Timestamps, Base):
    __tablename__ = "order_item"
    __table_args__ = (
        Index("ix_order_item_order_id", "order_id"),
        Index("ix_order_item_variant_id", "variant_id"),
        CheckConstraint("ordered_qty > 0", name="ordered_qty"),
        CheckConstraint("unit_price_paise > 0", name="unit_price_paise"),
        CheckConstraint("packed_qty BETWEEN 0 AND ordered_qty", name="packed_qty"),
        CheckConstraint("accepted_qty BETWEEN 0 AND packed_qty", name="accepted_qty"),
        CheckConstraint(
            "substitution_pref IN ('replace_similar','refund')", name="substitution_pref"
        ),
        Index("ix_order_item_substitute_for_item_id", "substitute_for_item_id"),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("customer_order.id", ondelete="RESTRICT"))
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variant.id", ondelete="RESTRICT"))
    name_en: Mapped[str] = mapped_column(Text)
    name_te: Mapped[str] = mapped_column(Text)
    pack_label_en: Mapped[str] = mapped_column(Text)
    pack_label_te: Mapped[str] = mapped_column(Text)
    unit_price_paise: Mapped[int] = mapped_column(BigInteger)
    mrp_paise: Mapped[int] = mapped_column(BigInteger)
    cod_eligible: Mapped[bool]
    ordered_qty: Mapped[int]
    # Empty until packed, and until handed over. Each can only be the same or less.
    packed_qty: Mapped[int | None]
    accepted_qty: Mapped[int | None]
    substitution_pref: Mapped[str] = mapped_column(Text, server_default="refund")
    # Set on an item sent in place of one that ran out.
    substitute_for_item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("order_item.id", ondelete="RESTRICT")
    )

    @property
    def final_qty(self) -> int:
        """How many the customer gets, as far as is known now."""
        for qty in (self.accepted_qty, self.packed_qty):
            if qty is not None:
                return qty
        return self.ordered_qty


class OrderEvent(UUIDPk, Timestamps, Base):
    """Every status an order has had, added to and never edited."""

    __tablename__ = "order_event"
    __table_args__ = (Index("ix_order_event_order_id", "order_id"),)

    order_id: Mapped[UUID] = mapped_column(ForeignKey("customer_order.id", ondelete="RESTRICT"))
    status: Mapped[OrderStatus] = mapped_column(OrderStatusType)
    actor_id: Mapped[UUID | None]
