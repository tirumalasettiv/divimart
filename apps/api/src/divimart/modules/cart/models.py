from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class CartItem(UUIDPk, Timestamps, Base):
    __tablename__ = "cart_item"
    __table_args__ = (
        UniqueConstraint("user_id", "variant_id"),
        Index("ix_cart_item_variant_id", "variant_id"),
        CheckConstraint("qty BETWEEN 1 AND 20", name="qty"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variant.id", ondelete="RESTRICT"))
    qty: Mapped[int]
    # The price the customer last saw, so a change can be pointed out before they pay it.
    seen_price_paise: Mapped[int] = mapped_column(BigInteger)
