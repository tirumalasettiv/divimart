from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from divimart.modules.cart.schemas import CartItemIn
from divimart.modules.orders.schemas import QuoteOut

type StandingWeek = Literal["planned", "placed", "skipped", "failed"]


class StandingOrderIn(BaseModel):
    items: Annotated[list[CartItemIn], Field(min_length=1, max_length=100)]
    address_id: UUID
    pay_all_online: bool


class SkipIn(BaseModel):
    is_skipped: bool


class OffSaleItemOut(BaseModel):
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int


class StandingOrderOut(BaseModel):
    quote: QuoteOut
    """The basket at today's prices. The order is priced on the day it is placed."""
    off_sale: list[OffSaleItemOut]
    """Also in the basket, but not sold right now. Ordered again once they are."""
    address_id: UUID
    pay_all_online: bool
    delivery_date: date
    places_at: datetime
    """When the order for this delivery is placed. The week cannot be skipped after that."""
    week: StandingWeek
    """What happens, or happened, for this delivery."""
