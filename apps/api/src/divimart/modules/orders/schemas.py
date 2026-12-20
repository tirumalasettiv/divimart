from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from divimart.core.db_types import OrderStatus
from divimart.core.types import Paise, SubstitutionPref
from divimart.modules.cart.schemas import CartOut


class PaymentOptionOut(BaseModel):
    pay_all_online: bool
    online_payable_paise: Paise
    cod_payable_paise: Paise


class QuoteOut(BaseModel):
    cart: CartOut
    options: list[PaymentOptionOut]
    """The ways this customer may pay for this cart. The first one is preselected."""
    substitution_default: SubstitutionPref


class SubstitutionIn(BaseModel):
    variant_id: UUID
    pref: SubstitutionPref


class OrderIn(BaseModel):
    address_id: UUID
    pay_all_online: bool
    substitutions: Annotated[list[SubstitutionIn], Field(max_length=100)] = []
    """What to do when an item runs out. Items left out follow the customer's profile."""


class OrderAddressOut(BaseModel):
    recipient_name: str
    line1: str
    landmark: str | None
    village_en: str
    village_te: str
    pincode: str


class OrderItemOut(BaseModel):
    id: UUID
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    ordered_qty: int
    final_qty: int
    """Less than ordered when some were short or rejected."""
    unit_price_paise: Paise
    line_total_paise: Paise
    substitution_pref: SubstitutionPref
    substitute_for_item_id: UUID | None
    """Set on an item sent in place of one that ran out."""


class OrderOut(BaseModel):
    id: UUID
    order_number: str
    status: OrderStatus
    placed_at: datetime
    cutoff_at: datetime
    is_slot_open: bool
    delivery_date: date
    payment_expires_at: datetime | None
    subtotal_paise: Paise
    delivery_fee_paise: Paise
    total_paise: Paise
    online_payable_paise: Paise
    cod_payable_paise: Paise
    cod_due_paise: Paise
    refunded_paise: Paise
    can_cancel: bool
    address: OrderAddressOut
    items: list[OrderItemOut]
