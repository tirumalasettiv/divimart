from typing import cast
from uuid import UUID

from procrastinate import JobContext, RetryStrategy

from divimart.core.jobs import job_app, sessions_of, settings_of
from divimart.core.time import utc_now
from divimart.integrations.sms import create_sms_sender
from divimart.modules.auth import service as auth
from divimart.modules.notifications import service
from divimart.modules.notifications.models import Notification


@job_app.task(
    name="notifications.send",
    pass_context=True,
    retry=RetryStrategy(max_attempts=5, exponential_wait=2),
)
async def send_notification(context: JobContext, notification_id: str) -> None:
    async with sessions_of(context)() as session:
        message = cast(
            Notification,
            await session.get(Notification, UUID(notification_id), with_for_update=True),
        )
        if message.sent_at:
            return
        contact = await auth.get_contact(session, message.user_id)
        if not contact.mobile:
            # The account was deleted before this was sent.
            return
        values = dict(message.values)
        if rider_id := values.pop("rider_id", None):
            rider = await auth.get_contact(session, UUID(rider_id))
            values["rider_mobile"] = rider.mobile
        settings = settings_of(context)
        if order_id := values.pop("order_id", None):
            values["link"] = f"{settings.app_base_url}/orders/{order_id}"
        if path := values.pop("path", None):
            values["link"] = f"{settings.app_base_url}{path}"
        await service.send_sms(
            create_sms_sender(settings),
            mobile=contact.mobile,
            language=contact.language,
            template=message.template,
            **values,
        )
        message.sent_at = utc_now()
        await session.commit()


@job_app.periodic(cron="*/10 * * * *")
@job_app.task(pass_context=True, queueing_lock="check_otp_budget")
async def check_otp_budget(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        await service.check_otp_budget(session, utc_now())
        await session.commit()
