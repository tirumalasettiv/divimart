from uuid import UUID

from procrastinate import JobContext, RetryStrategy

from divimart.core.jobs import job_app, sessions_of, settings_of
from divimart.integrations.razorpay import create_payment_gateway
from divimart.modules.payments import service, webhooks


@job_app.task(
    name="payments.process_webhook",
    pass_context=True,
    retry=RetryStrategy(max_attempts=5, exponential_wait=2),
)
async def process_webhook(context: JobContext, webhook_event_id: str) -> None:
    async with sessions_of(context)() as session:
        await webhooks.process(session, UUID(webhook_event_id))
        await session.commit()


@job_app.task(
    name="payments.send_refund",
    pass_context=True,
    retry=RetryStrategy(max_attempts=5, exponential_wait=2),
)
async def send_refund(context: JobContext, refund_id: str) -> None:
    settings = settings_of(context)
    gateway = create_payment_gateway(settings)
    async with sessions_of(context)() as session:
        sent = await service.send_refund(session, gateway, UUID(refund_id))
        if sent:
            # Nobody sends a webhook for pretend money, so it is made here.
            body, signature, event_id = gateway.refund_webhook(
                refund_id=refund_id, amount_paise=sent.amount_paise, outcome="processed"
            )
            await service.receive_webhook(
                session, settings, body=body, signature=signature, event_id=event_id
            )
        await session.commit()
