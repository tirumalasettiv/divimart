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


class Category(UUIDPk, Timestamps, Base):
    __tablename__ = "category"

    slug: Mapped[str] = mapped_column(Text, unique=True)
    name_en: Mapped[str] = mapped_column(Text)
    name_te: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int]
    cod_eligible: Mapped[bool] = mapped_column(server_default="false")


class Product(UUIDPk, Timestamps, Base):
    __tablename__ = "product"
    __table_args__ = (
        Index("ix_product_category_id", "category_id"),
        Index("ix_product_image_id", "image_id"),
    )

    category_id: Mapped[UUID] = mapped_column(ForeignKey("category.id", ondelete="RESTRICT"))
    slug: Mapped[str] = mapped_column(Text, unique=True)
    name_en: Mapped[str] = mapped_column(Text)
    name_te: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(server_default="0")
    # Null follows the category.
    cod_eligible_override: Mapped[bool | None]
    active: Mapped[bool] = mapped_column(server_default="false")
    image_id: Mapped[UUID | None] = mapped_column(ForeignKey("media_asset.id", ondelete="RESTRICT"))


class ProductVariant(UUIDPk, Timestamps, Base):
    __tablename__ = "product_variant"
    __table_args__ = (
        Index("ix_product_variant_product_id", "product_id"),
        CheckConstraint("unit IN ('g','kg','ml','l','piece','dozen')", name="unit"),
        CheckConstraint("pack_qty > 0", name="pack_qty"),
        CheckConstraint("price_paise > 0 AND price_paise <= mrp_paise", name="price_paise"),
        CheckConstraint("stock_qty >= 0", name="stock_qty"),
        CheckConstraint("reserved_qty >= 0 AND reserved_qty <= stock_qty", name="reserved_qty"),
    )

    product_id: Mapped[UUID] = mapped_column(ForeignKey("product.id", ondelete="RESTRICT"))
    sku: Mapped[str] = mapped_column(Text, unique=True)
    pack_label_en: Mapped[str] = mapped_column(Text)
    pack_label_te: Mapped[str] = mapped_column(Text)
    note_en: Mapped[str | None] = mapped_column(Text)
    note_te: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(Text)
    pack_qty: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    mrp_paise: Mapped[int] = mapped_column(BigInteger)
    price_paise: Mapped[int] = mapped_column(BigInteger)
    stock_qty: Mapped[int]
    reserved_qty: Mapped[int] = mapped_column(server_default="0")
    active: Mapped[bool] = mapped_column(server_default="true")


class SearchAlias(UUIDPk, Timestamps, Base):
    """Another word people use for a product, in lower case, such as "kandi pappu" for toor dal."""

    __tablename__ = "search_alias"
    __table_args__ = (UniqueConstraint("product_id", "alias"),)

    product_id: Mapped[UUID] = mapped_column(ForeignKey("product.id", ondelete="RESTRICT"))
    alias: Mapped[str] = mapped_column(Text)


class StockMovement(UUIDPk, Timestamps, Base):
    """Every change to stock, added to and never edited."""

    __tablename__ = "stock_movement"
    __table_args__ = (
        Index("ix_stock_movement_variant_id", "variant_id"),
        Index("ix_stock_movement_order_id", "order_id"),
        CheckConstraint("kind IN ('receive','reserve','release','pack','adjust')", name="kind"),
        CheckConstraint("qty > 0", name="qty"),
    )

    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variant.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(Text)
    qty: Mapped[int]
    # No foreign key: the order is written after its stock is reserved.
    order_id: Mapped[UUID | None]
