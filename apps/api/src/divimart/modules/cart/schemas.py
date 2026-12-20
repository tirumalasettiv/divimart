from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from divimart.core.types import Paise
from divimart.modules.cart.domain import MAX_QTY

_MAX_LINES = 100


class CartItemIn(BaseModel):
    variant_id: UUID
    qty: Annotated[int, Field(ge=1, le=MAX_QTY)]


class CartIn(BaseModel):
    items: Annotated[list[CartItemIn], Field(max_length=_MAX_LINES)]


class CartLineOut(BaseModel):
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int
    available_qty: int
    unit_price_paise: Paise
    line_total_paise: Paise
    previous_price_paise: Paise | None
    """Set when the price has changed since the customer last saw it."""
    cod_eligible: bool


class CartOut(BaseModel):
    lines: list[CartLineOut]
    item_count: int
    subtotal_paise: Paise
    cod_subtotal_paise: Paise
    online_subtotal_paise: Paise
    delivery_fee_paise: Paise
    total_paise: Paise
    free_delivery_from_paise: Paise
    free_delivery_gap_paise: Paise
    delivery_fee_percent: int
