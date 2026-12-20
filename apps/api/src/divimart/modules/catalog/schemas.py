from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from divimart.core.types import ORMModel, Paise
from divimart.modules.catalog.domain import Measure


class CategoryOut(ORMModel):
    slug: str
    name_en: str
    name_te: str


class VariantOut(BaseModel):
    id: UUID
    pack_label_en: str
    pack_label_te: str
    note_en: str | None
    note_te: str | None
    price_paise: Paise
    mrp_paise: Paise
    price_per_measure_paise: Paise
    measure: Measure
    in_stock: bool


class ProductOut(BaseModel):
    slug: str
    category_slug: str
    name_en: str
    name_te: str
    cod_eligible: bool
    image_id: UUID | None
    variants: list[VariantOut]


_Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
_Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]
_Price = Annotated[int, Field(gt=0, le=100_000_00)]
_Stock = Annotated[int, Field(ge=0, le=1_000_000)]
_PackQty = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=3)]
_Aliases = Annotated[list[_Name], Field(max_length=30)]
type Unit = Literal["g", "kg", "ml", "l", "piece", "dozen"]


class AdminCategoryOut(ORMModel):
    id: UUID
    slug: str
    name_en: str
    name_te: str
    cod_eligible: bool


class CategoryUpdate(BaseModel):
    cod_eligible: bool


class ProductIn(BaseModel):
    category_id: UUID
    slug: _Slug
    name_en: _Name
    name_te: _Name
    cod_eligible_override: bool | None = None
    """Nothing here follows the category."""
    active: bool = False
    image_id: UUID | None = None
    aliases: _Aliases = []


class ProductUpdate(BaseModel):
    """Only what is sent is changed."""

    category_id: UUID | None = None
    name_en: _Name | None = None
    name_te: _Name | None = None
    cod_eligible_override: bool | None = None
    active: bool | None = None
    image_id: UUID | None = None
    aliases: _Aliases | None = None


class VariantIn(BaseModel):
    sku: _Slug
    pack_label_en: _Name
    pack_label_te: _Name
    note_en: _Name | None = None
    note_te: _Name | None = None
    unit: Unit
    pack_qty: _PackQty
    mrp_paise: _Price
    price_paise: _Price
    stock_qty: _Stock
    active: bool = True


class VariantUpdate(BaseModel):
    """Only what is sent is changed."""

    pack_label_en: _Name | None = None
    pack_label_te: _Name | None = None
    note_en: _Name | None = None
    note_te: _Name | None = None
    mrp_paise: _Price | None = None
    price_paise: _Price | None = None
    stock_qty: _Stock | None = None
    active: bool | None = None


class AdminVariantOut(BaseModel):
    id: UUID
    sku: str
    pack_label_en: str
    pack_label_te: str
    note_en: str | None
    note_te: str | None
    unit: Unit
    pack_qty: Decimal
    mrp_paise: Paise
    price_paise: Paise
    stock_qty: int
    reserved_qty: int
    active: bool


class AdminProductOut(BaseModel):
    id: UUID
    category_id: UUID
    slug: str
    name_en: str
    name_te: str
    cod_eligible_override: bool | None
    cod_eligible: bool
    active: bool
    image_id: UUID | None
    aliases: list[str]
    variants: list[AdminVariantOut]


class ImportIn(BaseModel):
    csv: Annotated[str, Field(max_length=2_000_000)]
    is_dry_run: bool


class ImportChangeOut(BaseModel):
    line: int
    sku: str
    is_new: bool
    mrp_before_paise: Paise | None
    mrp_after_paise: Paise | None
    price_before_paise: Paise | None
    price_after_paise: Paise | None
    stock_before_qty: int | None
    stock_after_qty: int | None


class ImportErrorOut(BaseModel):
    line: int
    problem: str


class ImportOut(BaseModel):
    is_saved: bool
    changes: list[ImportChangeOut]
    errors: list[ImportErrorOut]
    unchanged_count: int
