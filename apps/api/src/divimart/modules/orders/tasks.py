import structlog
from procrastinate import JobContext

from divimart.core.jobs import job_app, sessions_of
from divimart.core.time import utc_now
from divimart.modules.orders import service
from divimart.modules.slots import service as slots

log = structlog.stdlib.get_logger()


@job_app.periodic(cron="* * * * *")
@job_app.task(pass_context=True, queueing_lock="close_due_slots")
async def close_due_slots(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        closed = await slots.close_due_slot(session, utc_now())
        if closed:
            await service.lock_orders(session, closed)
        await session.commit()


@job_app.periodic(cron="* * * * *")
@job_app.task(pass_context=True, queueing_lock="expire_unpaid_orders")
async def expire_unpaid_orders(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        expired = await service.expire_unpaid(session, utc_now())
        await session.commit()
    if expired:
        log.info("divimart.orders.expired", count=expired)


# 18:00 in India. It does nothing except on the evening before a cutoff.
@job_app.periodic(cron="30 12 * * *")
@job_app.task(pass_context=True, queueing_lock="remind_to_order")
async def remind_to_order(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        await service.remind_to_order(session, utc_now())
        await session.commit()
