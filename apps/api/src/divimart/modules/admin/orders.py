from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query

from divimart.core import audit, idempotency
from divimart.core.deps import ADMIN, ActorDep, IdempotencyKey, SessionDep
from divimart.core.logging import mask_mobile
from divimart.core.types import Page
from divimart.modules.admin.schemas import (
    AdminOrderOut,
    LastFourDigits,
    OrderEventOut,
    OrderFiltersOut,
    OrderRowOut,
    PaymentOut,
    RefundIn,
    RefundOut,
    RevealedMobilesOut,
    SlotChoiceOut,
    SlotStatus,
)
from divimart.modules.auth import service as auth
from divimart.modules.customers import service as customers
from divimart.modules.orders import service as orders
from divimart.modules.orders.router import order_out
from divimart.modules.payments import service as payments
from divimart.modules.payments.models import Refund
from divimart.modules.slots import service as slots
from divimart.modules.zones import service as zones
from divimart.modules.zones.schemas import ServiceAreaOut

_SLOTS_OFFERED = 52

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/orders")
async def search_orders(
    session: SessionDep,
    slot_id: UUID | None = None,
    area_id: UUID | None = None,
    payment_state: payments.PaymentState | None = None,
    customer_id: UUID | None = None,
    mobile_last4: LastFourDigits | None = None,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[OrderRowOut]:
    """Found by the last four digits only, so a full number never travels in a URL."""
    found, next_cursor = await orders.search_orders(
        session,
        slot_id=slot_id,
        area=await zones.get_area(session, area_id) if area_id else None,
        payment_state=payment_state,
        customer_id=customer_id,
        mobile_last4=mobile_last4,
        account_ids=await auth.find_by_last4(session, mobile_last4) if mobile_last4 else (),
        cursor=cursor,
        limit=limit,
    )
    mobiles = await auth.mobiles_of(session, {booked.order.user_id for booked in found})
    return Page(
        items=[row_out(booked, mobiles[booked.order.user_id]) for booked in found],
        next_cursor=str(next_cursor) if next_cursor else None,
    )


@router.get("/orders/filters")
async def list_order_filters(session: SessionDep) -> OrderFiltersOut:
    """The deliveries of the past year and every village, to choose from in the orders book."""
    newest = await slots.list_newest(session, _SLOTS_OFFERED)
    return OrderFiltersOut(
        slots=[
            SlotChoiceOut(
                id=slot.id,
                delivery_date=slot.delivery_date,
                status=cast(SlotStatus, slot.status),
            )
            for slot in newest
        ],
        areas=[ServiceAreaOut.model_validate(area) for area in await zones.list_areas(session)],
    )


@router.get("/orders/{order_id}")
async def get_any_order(session: SessionDep, order_id: UUID) -> AdminOrderOut:
    booked = await orders.get_booked(session, order_id)
    contact = await auth.get_contact(session, booked.order.user_id)
    paid = await payments.list_for_order(session, order_id)
    captured = sum(p.amount_paise for p in paid if p.status == "captured")
    return AdminOrderOut(
        order=order_out(booked),
        payment_state=booked.payment_state,
        customer_id=booked.order.user_id,
        is_cod_defaulter=(await customers.get_profile(session, booked.order.user_id)).cod_defaulter,
        customer_mobile_masked=mask_mobile(contact.mobile),
        recipient_mobile_masked=mask_mobile(booked.order.address_snapshot["recipient_mobile_e164"]),
        payments=[
            PaymentOut(
                method=payment.method,
                status=cast(payments.PaymentStatus, payment.status),
                amount_paise=payment.amount_paise,
                captured_at=payment.captured_at,
                razorpay_payment_id=payment.razorpay_payment_id,
            )
            for payment in paid
        ],
        refunds=[refund_out(r) for r in await payments.list_refunds(session, order_id)],
        refundable_paise=captured - booked.refunded_paise,
        events=[
            OrderEventOut(status=event.status, happened_at=event.created_at)
            for event in await orders.list_events(session, order_id)
        ],
    )


@router.post("/orders/{order_id}/reveal-mobile")
async def reveal_order_mobile(
    session: SessionDep, actor: ActorDep, order_id: UUID
) -> RevealedMobilesOut:
    booked = await orders.get_booked(session, order_id)
    contact = await auth.get_contact(session, booked.order.user_id)
    audit.record(
        session,
        actor=actor,
        action="order.mobile_revealed",
        entity="customer_order",
        entity_id=order_id,
    )
    await session.commit()
    return RevealedMobilesOut(
        customer_mobile=contact.mobile,
        recipient_mobile=booked.order.address_snapshot["recipient_mobile_e164"],
    )


@router.post("/refunds", status_code=201)
async def refund_order(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, body: RefundIn
) -> RefundOut:
    """Money the admin decides to give back. The system refunds cancelled, short and rejected items
    by itself.
    """

    async def work() -> RefundOut:
        requested = await payments.refund(
            session,
            actor=actor,
            order_id=body.order_id,
            amount_paise=body.amount_paise,
            reason="goodwill",
            note=body.note,
        )
        return refund_out(requested)

    refund = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation="refund_order",
        request=body,
        response_model=RefundOut,
        work=work,
    )
    await session.commit()
    return refund


@router.post("/refunds/{refund_id}/retry")
async def retry_refund(session: SessionDep, actor: ActorDep, refund_id: UUID) -> RefundOut:
    """For a refund the bank refused. A second tap is refused: the first one is on its way."""
    refund = refund_out(await payments.retry_refund(session, actor=actor, refund_id=refund_id))
    await session.commit()
    return refund


def refund_out(refund: Refund) -> RefundOut:
    return RefundOut(
        id=refund.id,
        amount_paise=refund.amount_paise,
        reason=cast(payments.RefundReason, refund.reason),
        note=refund.note,
        status=cast(payments.RefundStatus, refund.status),
        requested_at=refund.created_at,
        processed_at=refund.processed_at,
    )


def row_out(booked: orders.BookedOrder, mobile: str) -> OrderRowOut:
    order = booked.order
    return OrderRowOut(
        id=order.id,
        order_number=order.order_number,
        status=order.status,
        payment_state=booked.payment_state,
        placed_at=order.created_at,
        delivery_date=booked.slot.delivery_date,
        recipient_name=order.address_snapshot["recipient_name"],
        customer_mobile_masked=mask_mobile(mobile),
        village_en=order.address_snapshot["village_en"],
        village_te=order.address_snapshot["village_te"],
        total_paise=order.total_paise,
        cod_due_paise=booked.cod_due_paise,
    )
