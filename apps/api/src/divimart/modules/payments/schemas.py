from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from divimart.core.types import Paise


class RazorpayOrderIn(BaseModel):
    order_id: UUID


class RazorpayOrderOut(BaseModel):
    razorpay_order_id: str
    key_id: str
    amount_paise: Paise
    is_simulated: bool


class SimulatedPaymentIn(BaseModel):
    razorpay_order_id: str
    outcome: Literal["captured", "failed"]


class CheckoutSignatureIn(BaseModel):
    """What Razorpay Checkout hands the browser after a payment."""

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
