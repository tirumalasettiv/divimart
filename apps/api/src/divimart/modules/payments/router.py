from typing import Annotated, cast

from fastapi import APIRouter, Header, Request

from divimart.core import idempotency
from divimart.core.deps import (
    CUSTOMER,
    PUBLIC,
    ActorDep,
    IdempotencyKey,
    SessionDep,
    SettingsDep,
)
from divimart.integrations.razorpay import PaymentGateway, SimulatedRazorpay
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.orders import service as orders
from divimart.modules.payments import service
from divimart.modules.payments.schemas import (
    CheckoutSignatureIn,
    RazorpayOrderIn,
    RazorpayOrderOut,
    SimulatedPaymentIn,
)

_MAX_WEBHOOK_BYTES = 1024 * 1024

router = APIRouter(tags=["payments"])
# Mounted only while payments are simulated, which Settings allows only in dev.
simulator_router = APIRouter(tags=["payments"], dependencies=[CUSTOMER])


@router.post("/payments/razorpay/order", dependencies=[CUSTOMER, ACTIVE_ACCOUNT])
async def start_payment(
    request: Request,
    session: SessionDep,
    actor: ActorDep,
    key: IdempotencyKey,
    body: RazorpayOrderIn,
) -> RazorpayOrderOut:
    gateway = cast(PaymentGateway, request.app.state.payment_gateway)

    async def work() -> RazorpayOrderOut:
        order = await orders.hold_for_payment(session, actor.user_id, body.order_id)
        payment = await service.start_online(
            session, gateway, order_id=order.id, order_number=order.order_number
        )
        assert payment.razorpay_order_id is not None  # noqa: S101
        return RazorpayOrderOut(
            razorpay_order_id=payment.razorpay_order_id,
            key_id=gateway.key_id,
            amount_paise=payment.amount_paise,
            is_simulated=isinstance(gateway, SimulatedRazorpay),
        )

    started = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation="start_payment",
        request=body,
        response_model=RazorpayOrderOut,
        work=work,
    )
    await session.commit()
    return started


@router.post("/payments/razorpay/verify", dependencies=[CUSTOMER], status_code=204)
async def verify_checkout(settings: SettingsDep, body: CheckoutSignatureIn) -> None:
    """Changes nothing: only the webhook marks an order as paid."""
    service.check_checkout_signature(
        settings,
        razorpay_order_id=body.razorpay_order_id,
        razorpay_payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
    )


@router.post("/webhooks/razorpay", dependencies=[PUBLIC], status_code=204)
async def receive_razorpay_webhook(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    x_razorpay_signature: Annotated[str, Header()] = "",
    x_razorpay_event_id: Annotated[str, Header()] = "",
) -> None:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > _MAX_WEBHOOK_BYTES:
            raise service.WebhookRejected
    await service.receive_webhook(
        session,
        settings,
        body=bytes(body),
        signature=x_razorpay_signature,
        event_id=x_razorpay_event_id,
    )
    await session.commit()


@simulator_router.post("/dev/payments/simulate", status_code=204)
async def simulate_payment(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    body: SimulatedPaymentIn,
) -> None:
    """Stands in for paying on Razorpay: sends the API the webhook Razorpay would send."""
    gateway = cast(SimulatedRazorpay, request.app.state.payment_gateway)
    payment = await service.find_online(session, body.razorpay_order_id)
    await orders.hold_for_payment(session, actor.user_id, payment.order_id)
    raw, signature, event_id = gateway.payment_webhook(
        razorpay_order_id=body.razorpay_order_id,
        amount_paise=payment.amount_paise,
        outcome=body.outcome,
    )
    await service.receive_webhook(
        session, settings, body=raw, signature=signature, event_id=event_id
    )
    await session.commit()
