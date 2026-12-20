from datetime import date, datetime, time
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from divimart.core.db_types import OrderStatus, PaymentMethod, Role
from divimart.core.types import Language, Paise
from divimart.modules.cart.domain import MAX_QTY
from divimart.modules.complaints.schemas import AdminComplaintOut
from divimart.modules.delivery.schemas import BatchStatus
from divimart.modules.orders.schemas import OrderOut
from divimart.modules.payments.service import (
    PaymentState,
    PaymentStatus,
    RefundReason,
    RefundStatus,
)
from divimart.modules.zones.schemas import ServiceAreaOut

type SlotStatus = Literal["scheduled", "open", "closed", "dispatched", "completed"]

_Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
CustomerName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
LastFourDigits = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}$")]


class SlotSummaryOut(BaseModel):
    slot_id: UUID
    cutoff_at: datetime
    delivery_date: date
    order_count: int
    paid_online_paise: Paise
    cod_due_paise: Paise
    failed_refund_order_ids: list[UUID]


class SlotChoiceOut(BaseModel):
    id: UUID
    delivery_date: date
    status: SlotStatus


class OrderFiltersOut(BaseModel):
    slots: list[SlotChoiceOut]
    areas: list[ServiceAreaOut]


class OrderRowOut(BaseModel):
    id: UUID
    order_number: str
    status: OrderStatus
    payment_state: PaymentState
    placed_at: datetime
    delivery_date: date
    recipient_name: str
    customer_mobile_masked: str
    village_en: str
    village_te: str
    total_paise: Paise
    cod_due_paise: Paise


class PaymentOut(BaseModel):
    method: PaymentMethod
    status: PaymentStatus
    amount_paise: Paise
    captured_at: datetime | None
    razorpay_payment_id: str | None


class OrderEventOut(BaseModel):
    status: OrderStatus
    happened_at: datetime


class RefundOut(BaseModel):
    id: UUID
    amount_paise: Paise
    reason: RefundReason
    note: str | None
    status: RefundStatus
    requested_at: datetime
    processed_at: datetime | None


class RefundIn(BaseModel):
    order_id: UUID
    amount_paise: Annotated[int, Field(gt=0)]
    note: _Reason


class AdminOrderOut(BaseModel):
    order: OrderOut
    payment_state: PaymentState
    customer_id: UUID
    is_cod_defaulter: bool
    customer_mobile_masked: str
    recipient_mobile_masked: str
    payments: list[PaymentOut]
    refunds: list[RefundOut]
    refundable_paise: Paise
    events: list[OrderEventOut]


class RevealedMobilesOut(BaseModel):
    customer_mobile: str
    recipient_mobile: str


class CustomerRowOut(BaseModel):
    id: UUID
    name: str | None
    mobile_masked: str
    village_en: str | None
    village_te: str | None
    is_cod_defaulter: bool
    joined_at: datetime


class CustomerAddressOut(BaseModel):
    id: UUID
    recipient_name: str
    recipient_mobile_masked: str
    line1: str
    landmark: str | None
    area: ServiceAreaOut
    is_default: bool


class CodFlagEventOut(BaseModel):
    is_flagged: bool
    reason: str
    changed_at: datetime


class CustomerOut(BaseModel):
    id: UUID
    mobile_masked: str
    language: Language
    joined_at: datetime
    is_cod_defaulter: bool
    flag_events: list[CodFlagEventOut]
    cod_failures: list[OrderRowOut]
    addresses: list[CustomerAddressOut]


class CustomerUpdate(BaseModel):
    is_cod_defaulter: bool
    reason: _Reason


class RevealedMobileOut(BaseModel):
    mobile: str


class SettingsIn(BaseModel):
    delivery_fee_free_from_paise: Paise
    delivery_fee_percent: Annotated[int, Field(ge=0, le=100)]
    is_online_checkout_on: bool
    is_telugu_on: bool
    proof_retention_months: Annotated[int, Field(ge=1, le=120)]
    location_mismatch_metres: Annotated[int, Field(gt=0, le=100_000)]


class SettingsOut(SettingsIn):
    model_config = ConfigDict(from_attributes=True)


class ShopStatusOut(BaseModel):
    is_online_checkout_on: bool
    is_telugu_on: bool


class ScheduleIn(BaseModel):
    """Weekdays count from Monday = 0. Times are India time."""

    cutoff_weekday: Annotated[int, Field(ge=0, le=5)]
    cutoff_time: time
    delivery_weekday: Annotated[int, Field(ge=1, le=6)]
    holidays: Annotated[list[date], Field(max_length=60)]

    @model_validator(mode="after")
    def _cutoff_comes_first(self) -> Self:
        if self.cutoff_weekday >= self.delivery_weekday:
            raise ValueError("orders must close before the delivery day")
        return self


class ScheduleOut(ScheduleIn):
    model_config = ConfigDict(from_attributes=True)


class CloseSlotIn(BaseModel):
    reason: _Reason


class PickLineOut(BaseModel):
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int


class PickListOut(BaseModel):
    delivery_date: date
    is_final: bool
    """False while orders can still come in."""
    lines: list[PickLineOut]


class PackingSlipOut(BaseModel):
    order: OrderOut
    payment_state: PaymentState
    is_cod_defaulter: bool


class PackingSlipsOut(BaseModel):
    """Every order of one delivery, grouped by village. All at once, because it is printed."""

    delivery_date: date
    is_final: bool
    slips: list[PackingSlipOut]
    replacements: list[AdminComplaintOut]
    """Promised to customers whose last delivery had a problem. Nothing is to be collected."""


class ShortItemIn(BaseModel):
    item_id: UUID
    packed_qty: Annotated[int, Field(ge=0)]
    substitute_variant_id: UUID | None = None
    """What to send in place of the missing ones, if the customer allows it."""


class ShortItemsIn(BaseModel):
    items: Annotated[list[ShortItemIn], Field(min_length=1, max_length=100)]


class SubstituteOut(BaseModel):
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    price_paise: Paise
    """What the customer would pay: never more than for the missing item."""
    available_qty: int


class PackedOut(BaseModel):
    packed_count: int


class HandoverOut(BaseModel):
    expected_paise: Paise
    cash_received_paise: Paise
    upi_received_paise: Paise
    variance_paise: int
    note: str | None


class BatchOut(BaseModel):
    id: UUID
    route_code: str
    status: BatchStatus
    rider_id: UUID | None
    rider_name: str | None
    stop_count: int
    pending_count: int
    failed_count: int
    conflict_count: int
    manifest_photo_count: int
    cod_due_paise: Paise
    cash_collected_paise: Paise
    upi_collected_paise: Paise
    handover: HandoverOut | None


class StatusCountOut(BaseModel):
    status: OrderStatus
    count: int


class FulfilmentOut(BaseModel):
    """Where one delivery stands, from packing to counted cash."""

    slot_id: UUID
    delivery_date: date
    slot_status: SlotStatus
    order_counts: list[StatusCountOut]
    unassigned_count: int
    """Orders that are in no round yet."""
    batches: list[BatchOut]


class RiderOut(BaseModel):
    id: UUID
    name: str | None
    mobile_masked: str


class BatchUpdate(BaseModel):
    rider_id: UUID


class ManifestPhotoIn(BaseModel):
    photo_id: UUID


class HandoverIn(BaseModel):
    cash_received_paise: Paise
    upi_received_paise: Paise
    note: _Reason | None = None


class PictureLinkOut(BaseModel):
    url: str


class PhoneOrderItemIn(BaseModel):
    variant_id: UUID
    qty: Annotated[int, Field(ge=1, le=MAX_QTY)]


class PhoneQuoteIn(BaseModel):
    items: Annotated[list[PhoneOrderItemIn], Field(min_length=1, max_length=100)]


class PhoneOrderIn(PhoneQuoteIn):
    address_id: UUID
    pay_all_online: bool


class VillageSalesOut(BaseModel):
    village_en: str
    village_te: str
    order_count: int
    sales_paise: Paise
    cod_failure_count: int


class CategorySalesOut(BaseModel):
    name_en: str
    name_te: str
    sales_paise: Paise


class WeeklyReportOut(BaseModel):
    """One delivery in numbers. Goods and fees are what delivered orders were worth; online is what
    was paid there less refunds, and cod is what riders collected.
    """

    slot_id: UUID
    delivery_date: date
    order_count: int
    delivered_count: int
    goods_paise: Paise
    fees_paise: Paise
    online_paise: int
    cod_paise: Paise
    refunded_paise: Paise
    short_item_count: int
    complaint_count: int
    villages: list[VillageSalesOut]
    categories: list[CategorySalesOut]


class AuditEntryOut(BaseModel):
    id: UUID
    happened_at: datetime
    action: str
    entity: str
    entity_id: UUID | None
    actor_id: UUID | None
    actor_role: Role | None
    actor_name: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
