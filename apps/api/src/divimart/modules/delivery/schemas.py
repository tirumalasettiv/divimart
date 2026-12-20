from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

from divimart.core.db_types import OrderStatus
from divimart.core.types import Paise

type StopStatus = Literal["pending", "delivered", "partially_delivered", "failed"]
type BatchStatus = Literal["planned", "out", "reconciled"]
type CodMode = Literal["cash", "upi"]

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
_SignerName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class RejectedItemIn(BaseModel):
    item_id: UUID
    rejected_qty: Annotated[int, Field(gt=0)]


class GpsIn(BaseModel):
    lat: Annotated[Decimal, Field(ge=-90, le=90)]
    lng: Annotated[Decimal, Field(ge=-180, le=180)]
    accuracy_m: Annotated[int, Field(ge=0)]


class _Outcome(BaseModel):
    result: Literal["delivered", "failed"]
    failure_reason: Reason | None = None
    rejected: Annotated[list[RejectedItemIn], Field(max_length=100)] = []
    cod_collected_paise: Paise = 0
    cod_mode: CodMode | None = None
    cod_short_reason: Reason | None = None
    signer_name: _SignerName | None = None
    recorded_at: AwareDatetime

    @model_validator(mode="after")
    def _a_failure_has_a_reason_and_nothing_else(self) -> Self:
        if self.result == "failed":
            if not self.failure_reason:
                raise ValueError("a failed delivery needs a reason")
            if self.rejected or self.cod_collected_paise:
                raise ValueError("nothing was handed over or collected at a failed delivery")
        if self.cod_collected_paise and not self.cod_mode:
            raise ValueError("say whether it was cash or UPI")
        return self


class RiderOutcomeIn(_Outcome):
    """What happened at the door. Amounts due are worked out here; the phone only says what it
    collected.
    """

    signature_id: UUID | None = None
    photo_id: UUID | None = None
    gps: GpsIn | None = None


class PaperOutcomeIn(_Outcome):
    """The same, copied by an admin from the printed sheet."""

    has_paper_signature: bool = False


class StopItemOut(BaseModel):
    id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int
    unit_price_paise: Paise
    is_prepaid: bool


class StopOut(BaseModel):
    id: UUID
    sequence: int
    status: StopStatus
    order_id: UUID
    order_number: str
    recipient_name: str
    recipient_mobile: str
    line1: str
    landmark: str | None
    village_en: str
    village_te: str
    pincode: str
    items: list[StopItemOut]
    cod_due_paise: Paise
    cod_collected_paise: Paise
    is_cod_defaulter: bool
    failure_reason: str | None
    has_conflict: bool


class RoundOut(BaseModel):
    """A rider's round with everything needed at the door."""

    id: UUID
    route_code: str
    status: BatchStatus
    delivery_date: date
    rider_name: str | None
    cod_due_paise: Paise
    stops: list[StopOut]


class StopResultOut(BaseModel):
    id: UUID
    status: StopStatus
    order_status: OrderStatus


class ProofOut(BaseModel):
    status: StopStatus
    signer_name: str | None
    is_on_paper: bool
    signature_url: str | None
    photo_url: str | None
    gps_lat: Decimal | None
    gps_lng: Decimal | None
    gps_accuracy_m: int | None
    distance_m: int | None
    needs_review: bool
    captured_at: datetime
    received_at: datetime
    rider_name: str | None
