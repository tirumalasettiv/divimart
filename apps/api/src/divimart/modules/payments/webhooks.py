"""What a stored payment event does to its payment and order."""

from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import audit
from divimart.core.time import utc_now
from divimart.modules.notifications import service as notifications
from divimart.modules.orders import service as orders
from divimart.modules.payments import service
from divimart.modules.payments.models import WebhookEvent

log = structlog.stdlib.get_logger()


async def process(session: AsyncSession, webhook_event_id: UUID) -> None:
    """Safe to run again, and for events that arrive late or out of order."""
    event = (
        await session.scalars(
            select(WebhookEvent).where(WebhookEvent.id == webhook_event_id).with_for_update()
        )
    ).one()
    if event.processed_at:
        return
    event.processed_at = utc_now()
    if event.event_type in {"refund.processed", "refund.failed"}:
        await _settle_refund(session, event)
    if event.event_type not in {"payment.captured", "payment.failed"}:
        return

    reported = event.payload["payload"]["payment"]["entity"]
    payment = await service.find_online(session, reported["order_id"])
    # Slot, order, payment: the order everything else takes them in, so nothing can deadlock.
    order, slot = await orders.hold_with_slot(session, payment.order_id)
    await session.refresh(payment, with_for_update=True)
    if payment.status == "captured":
        return
    if event.event_type == "payment.failed":
        payment.status = "failed"
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="payment_failed",
            event=order.id,
            order_number=order.order_number,
        )
        return
    if reported["amount"] != payment.amount_paise:
        log.error("divimart.payments.amount_mismatch", payment_id=str(payment.id))
        return

    payment.status = "captured"
    payment.razorpay_payment_id = reported["id"]
    payment.captured_at = utc_now()
    audit.record(
        session,
        actor=None,
        action="payment.captured",
        entity="payment",
        entity_id=payment.id,
        after={"amount_paise": payment.amount_paise},
    )
    await session.flush()
    if not await orders.confirm_paid(session, order, slot):
        log.warning("divimart.payments.captured_too_late", payment_id=str(payment.id))
        await service.refund_rest(session, actor=None, order_id=order.id, reason="late_payment")


async def _settle_refund(session: AsyncSession, event: WebhookEvent) -> None:
    reported = event.payload["payload"]["refund"]["entity"]
    has_succeeded = event.event_type == "refund.processed"
    settled = await service.settle_refund(
        session, UUID(reported["notes"]["refund_id"]), has_succeeded=has_succeeded
    )
    if settled and has_succeeded:
        order_id, refund = settled
        order = (await orders.get_booked(session, order_id)).order
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="refund_processed",
            event=refund.id,
            order_number=order.order_number,
            amount_paise=refund.amount_paise,
        )
