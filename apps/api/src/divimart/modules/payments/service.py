"""Payment records. Only a signed webhook ever marks an online payment as paid."""

import hmac
import json
from collections.abc import Collection, Sequence
from typing import Literal, cast
from uuid import UUID

import structlog
from sqlalchemy import BigInteger, ColumnElement, case, func, select, update
from sqlalchemy import cast as cast_sql
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from divimart.core import audit
from divimart.core.config import Settings
from divimart.core.db_types import PaymentMethod
from divimart.core.errors import ApiError, InvalidTransition, NotFound
from divimart.core.jobs import defer
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.integrations.razorpay import PaymentGateway, sign
from divimart.modules.payments.models import Payment, Refund, WebhookEvent

log = structlog.stdlib.get_logger()

type PaymentStatus = Literal[
    "created", "captured", "failed", "cod_pending", "cod_collected", "cod_failed", "cod_voided"
]
type PaymentState = Literal["unpaid", "cod_due", "paid", "nothing_due"]
type RefundReason = Literal[
    "short_item",
    "door_rejection",
    "complaint",
    "cancellation",
    "failed_delivery",
    "late_payment",
    "goodwill",
]
type RefundStatus = Literal["requested", "processing", "processed", "failed"]


class WebhookRejected(ApiError):
    status, code = 400, "webhook_rejected"
    title_en = "The webhook was not accepted."
    title_te = "వెబ్‌హుక్ అంగీకరించబడలేదు."


def create_for_order(
    session: AsyncSession, *, order_id: UUID, online_paise: int, cod_paise: int
) -> None:
    for method, status, amount in (
        (PaymentMethod.RAZORPAY, "created", online_paise),
        (PaymentMethod.COD, "cod_pending", cod_paise),
    ):
        if amount:
            session.add(
                Payment(order_id=order_id, method=method, status=status, amount_paise=amount)
            )


async def start_online(
    session: AsyncSession, gateway: PaymentGateway, *, order_id: UUID, order_number: str
) -> Payment:
    """Asking again for the same order reuses its Razorpay order, so it cannot be paid twice."""
    payment = (
        await session.scalars(
            select(Payment)
            .where(Payment.order_id == order_id, Payment.method == PaymentMethod.RAZORPAY)
            .with_for_update()
        )
    ).one()
    if payment.razorpay_order_id is None:
        payment.razorpay_order_id = await gateway.create_order(
            amount_paise=payment.amount_paise, receipt=order_number
        )
    return payment


class SignatureInvalid(ApiError):
    status, code = 400, "signature_invalid"
    title_en = "We could not check that payment. Your order page will show when it arrives."
    title_te = "ఆ చెల్లింపును సరిచూడలేకపోయాము. అది అందినప్పుడు ఆర్డర్ పేజీలో కనిపిస్తుంది."


class RefundTooLarge(ApiError):
    status, code = 409, "refund_too_large"
    title_en = "That is more than is left to refund on this order."
    title_te = "ఈ ఆర్డర్‌లో తిరిగి ఇవ్వడానికి మిగిలిన దానికంటే అది ఎక్కువ."


def state_of(order_id: InstrumentedAttribute[UUID]) -> ColumnElement[PaymentState]:
    """What is still owed on the order in the surrounding query, as a column to show or filter by.

    `unpaid`: the online part has not arrived. `cod_due`: only the cash part is still to come.
    `nothing_due`: no money came and none is expected, such as a cancelled cash order.
    """
    online_missing = (Payment.method == PaymentMethod.RAZORPAY) & (Payment.status != "captured")
    state = case(
        (func.bool_or(online_missing), "unpaid"),
        (func.bool_or(Payment.status == "cod_pending"), "cod_due"),
        (func.bool_or(Payment.status.in_(("captured", "cod_collected"))), "paid"),
        else_="nothing_due",
    )
    return cast(
        ColumnElement[PaymentState],
        select(state).where(Payment.order_id == order_id).scalar_subquery(),
    )


def refunded_of(order_id: InstrumentedAttribute[UUID]) -> ColumnElement[int]:
    """How much of the order in the surrounding query has gone back or is on its way."""
    return (
        select(cast_sql(func.coalesce(func.sum(Refund.amount_paise), 0), BigInteger))
        .join(Payment, Payment.id == Refund.payment_id)
        .where(Payment.order_id == order_id, Refund.status != "failed")
        .scalar_subquery()
    )


def cod_due_of(order_id: InstrumentedAttribute[UUID]) -> ColumnElement[int]:
    """The cash still to be collected for the order in the surrounding query."""
    return (
        select(cast_sql(func.coalesce(func.sum(Payment.amount_paise), 0), BigInteger))
        .where(Payment.order_id == order_id, Payment.status == "cod_pending")
        .scalar_subquery()
    )


def cod_failed(order_id: InstrumentedAttribute[UUID]) -> ColumnElement[bool]:
    return (
        select(Payment.id)
        .where(Payment.order_id == order_id, Payment.status == "cod_failed")
        .exists()
    )


async def orders_with_failed_cod(session: AsyncSession, order_ids: Collection[UUID]) -> set[UUID]:
    return set(
        await session.scalars(
            select(Payment.order_id).where(
                Payment.order_id.in_(order_ids), Payment.status == "cod_failed"
            )
        )
    )


def check_checkout_signature(
    settings: Settings, *, razorpay_order_id: str, razorpay_payment_id: str, signature: str
) -> None:
    """Only tells the browser that its payment looks real. The order waits for the webhook."""
    secret = settings.razorpay_key_secret.get_secret_value()
    expected = sign(f"{razorpay_order_id}|{razorpay_payment_id}".encode(), secret)
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        log.warning("divimart.payments.signature_invalid")
        raise SignatureInvalid


async def list_for_order(session: AsyncSession, order_id: UUID) -> Sequence[Payment]:
    """The online part first."""
    return (
        await session.scalars(
            select(Payment).where(Payment.order_id == order_id).order_by(Payment.method)
        )
    ).all()


async def find_online(session: AsyncSession, razorpay_order_id: str) -> Payment:
    payment = await session.scalar(
        select(Payment).where(Payment.razorpay_order_id == razorpay_order_id)
    )
    if payment is None:
        raise NotFound
    return payment


async def refund(
    session: AsyncSession,
    *,
    actor: Actor | None,
    order_id: UUID,
    amount_paise: int,
    reason: RefundReason,
    note: str | None = None,
) -> Refund:
    """Never more than was paid online and not yet refunded, however many ask at once."""
    payment = await _hold_captured(session, order_id)
    if payment is None or amount_paise > payment.amount_paise - await _refunded(session, payment):
        raise RefundTooLarge
    return await _request_refund(session, payment, actor, amount_paise, reason, note)


async def refund_up_to(
    session: AsyncSession,
    *,
    actor: Actor,
    order_id: UUID,
    amount_paise: int,
    reason: RefundReason,
) -> int:
    """For goods the customer is not getting. An earlier goodwill refund may have used up part of
    the payment; what is left is refunded, and packing or the delivery goes on. Returns how much.
    """
    payment = await _hold_captured(session, order_id)
    left = payment.amount_paise - await _refunded(session, payment) if payment else 0
    amount = min(amount_paise, left)
    if payment is None or amount == 0:
        return 0
    await _request_refund(session, payment, actor, amount, reason, None)
    return amount


async def refund_rest(
    session: AsyncSession, *, actor: Actor | None, order_id: UUID, reason: RefundReason
) -> int:
    """Gives back everything paid online that has not been refunded yet. Returns how much."""
    payment = await _hold_captured(session, order_id)
    rest = payment.amount_paise - await _refunded(session, payment) if payment else 0
    if payment is None or rest == 0:
        return 0
    await _request_refund(session, payment, actor, rest, reason, None)
    return rest


async def retry_refund(session: AsyncSession, *, actor: Actor, refund_id: UUID) -> Refund:
    found = await session.get(Refund, refund_id)
    if found is None:
        raise NotFound
    payment = (
        await session.scalars(
            select(Payment).where(Payment.id == found.payment_id).with_for_update()
        )
    ).one()
    await session.refresh(found, with_for_update=True)
    if found.status != "failed":
        raise InvalidTransition
    if found.amount_paise > payment.amount_paise - await _refunded(session, payment):
        raise RefundTooLarge
    found.status, found.razorpay_refund_id = "requested", None
    found.attempts += 1
    _audit_refund(session, actor, "payment.refund_retried", found)
    await defer(session, "payments.send_refund", refund_id=str(found.id))
    return found


async def send_refund(
    session: AsyncSession, gateway: PaymentGateway, refund_id: UUID
) -> Refund | None:
    """Asks the provider for the refund. None if that was done before."""
    found = (
        await session.scalars(select(Refund).where(Refund.id == refund_id).with_for_update())
    ).one()
    if found.status != "requested":
        return None
    payment = (await session.scalars(select(Payment).where(Payment.id == found.payment_id))).one()
    found.razorpay_refund_id = await gateway.create_refund(
        razorpay_payment_id=payment.razorpay_payment_id or "",
        amount_paise=found.amount_paise,
        refund_id=str(found.id),
        attempt=found.attempts,
    )
    found.status = "processing"
    return found


async def list_refunds(session: AsyncSession, order_id: UUID) -> Sequence[Refund]:
    return (
        await session.scalars(
            select(Refund)
            .join(Payment, Payment.id == Refund.payment_id)
            .where(Payment.order_id == order_id)
            .order_by(Refund.id)
        )
    ).all()


async def failed_refund_orders(session: AsyncSession) -> Sequence[UUID]:
    """Orders with a refund an admin must look at."""
    return (
        await session.scalars(
            select(Payment.order_id)
            .join(Refund, Refund.payment_id == Payment.id)
            .where(Refund.status == "failed")
            .distinct()
        )
    ).all()


async def settle_refund(
    session: AsyncSession, refund_id: UUID, *, has_succeeded: bool
) -> tuple[UUID, Refund] | None:
    """What the provider reported. Returns the order and refund if this was news."""
    found = await session.get(Refund, refund_id, with_for_update=True)
    if found is None:
        raise NotFound
    if found.status not in ("requested", "processing"):
        return None
    found.status = "processed" if has_succeeded else "failed"
    found.processed_at = utc_now() if has_succeeded else None
    _audit_refund(session, None, f"payment.refund_{found.status}", found)
    if not has_succeeded:
        log.error("divimart.payments.refund_failed", refund_id=str(found.id))
    payment = (await session.scalars(select(Payment).where(Payment.id == found.payment_id))).one()
    return payment.order_id, found


async def void_cod(session: AsyncSession, order_id: UUID) -> None:
    """No cash is to be collected for this order any more."""
    await _change_cod(session, order_id, current="cod_pending", target="cod_voided")


async def reduce_cod(session: AsyncSession, order_id: UUID, by_paise: int) -> None:
    """For goods the customer is not getting. Nothing is due once nothing is left."""
    payment = await _hold_cod(session, order_id)
    if payment is None or by_paise == 0:
        return
    if by_paise >= payment.amount_paise:
        payment.status = "cod_voided"
    else:
        payment.amount_paise -= by_paise


async def settle_cod(session: AsyncSession, order_id: UUID, *, was_collected: bool) -> None:
    """What happened at the door. No code flags a customer because of it."""
    payment = await _hold_cod(session, order_id)
    if payment:
        payment.status = "cod_collected" if was_collected else "cod_failed"


async def _hold_cod(session: AsyncSession, order_id: UUID) -> Payment | None:
    payment: Payment | None = await session.scalar(
        select(Payment)
        .where(Payment.order_id == order_id, Payment.status == "cod_pending")
        .with_for_update()
    )
    return payment


async def restore_cod(session: AsyncSession, order_id: UUID) -> None:
    await _change_cod(session, order_id, current="cod_voided", target="cod_pending")


async def _change_cod(session: AsyncSession, order_id: UUID, *, current: str, target: str) -> None:
    await session.execute(
        update(Payment)
        .where(
            Payment.order_id == order_id,
            Payment.method == PaymentMethod.COD,
            Payment.status == current,
        )
        .values(status=target)
    )


async def _hold_captured(session: AsyncSession, order_id: UUID) -> Payment | None:
    """The online payment, locked, so two refunds cannot both spend what is left of it."""
    payment: Payment | None = await session.scalar(
        select(Payment)
        .where(Payment.order_id == order_id, Payment.status == "captured")
        .with_for_update()
    )
    return payment


async def _refunded(session: AsyncSession, payment: Payment) -> int:
    total = await session.scalar(
        select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
            Refund.payment_id == payment.id, Refund.status != "failed"
        )
    )
    return int(total or 0)


async def _request_refund(
    session: AsyncSession,
    payment: Payment,
    actor: Actor | None,
    amount_paise: int,
    reason: RefundReason,
    note: str | None,
) -> Refund:
    requested = Refund(
        payment_id=payment.id,
        amount_paise=amount_paise,
        reason=reason,
        note=note,
        status="requested",
        attempts=1,
        requested_by_id=actor.user_id if actor else None,
    )
    session.add(requested)
    await session.flush()
    _audit_refund(session, actor, "payment.refund_requested", requested)
    await defer(session, "payments.send_refund", refund_id=str(requested.id))
    return requested


def _audit_refund(session: AsyncSession, actor: Actor | None, action: str, changed: Refund) -> None:
    audit.record(
        session,
        actor=actor,
        action=action,
        entity="refund",
        entity_id=changed.id,
        after={"amount_paise": changed.amount_paise, "reason": changed.reason},
    )


async def receive_webhook(
    session: AsyncSession, settings: Settings, *, body: bytes, signature: str, event_id: str
) -> None:
    """Checks the signature on the exact bytes received, then stores the event for the worker.

    Razorpay may send an event more than once. Only the first copy is stored and processed.
    """
    expected = sign(body, settings.razorpay_webhook_secret.get_secret_value())
    if not event_id or not hmac.compare_digest(expected.encode(), signature.encode()):
        log.warning("divimart.payments.webhook_rejected")
        raise WebhookRejected
    payload = json.loads(body)
    stored_id = await session.scalar(
        insert(WebhookEvent)
        .values(
            provider="razorpay",
            event_id=event_id,
            event_type=payload["event"],
            payload=payload,
        )
        .on_conflict_do_nothing()
        .returning(WebhookEvent.id)
    )
    if stored_id:
        await defer(session, "payments.process_webhook", webhook_event_id=str(stored_id))
