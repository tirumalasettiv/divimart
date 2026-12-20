from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from divimart.core.types import Paise

type ComplaintReason = Literal["damaged", "spoiled", "wrong_item", "missing", "other"]
type ComplaintStatus = Literal["open", "refunded", "cash_refunded", "replaced", "rejected"]

_Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ComplaintIn(BaseModel):
    order_item_id: UUID
    reason: ComplaintReason
    note: _Text | None = None
    photo_id: UUID


class ComplaintOut(BaseModel):
    id: UUID
    order_id: UUID
    order_item_id: UUID
    name_en: str
    name_te: str
    reason: ComplaintReason
    note: str | None
    status: ComplaintStatus
    refund_paise: Paise
    replacement_date: date | None
    answer: str | None
    made_at: datetime


class AdminComplaintOut(BaseModel):
    complaint: ComplaintOut
    order_number: str
    recipient_name: str
    village_en: str
    village_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int
    line_total_paise: Paise
    is_prepaid: bool


class ResolveIn(BaseModel):
    """A prepaid item is refunded online. A cash item is paid back by hand and only written down."""

    decision: Literal["refund", "replace", "reject"]
    refund_paise: Annotated[int, Field(ge=0)] = 0
    answer: _Text

    @model_validator(mode="after")
    def _a_refund_has_an_amount(self) -> Self:
        if (self.decision == "refund") != (self.refund_paise > 0):
            raise ValueError("give an amount for a refund, and only for a refund")
        return self
