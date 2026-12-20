from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime
from uuid import UUID

import structlog
from procrastinate import JobContext
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.jobs import job_app, sessions_of
from divimart.core.time import utc_now
from divimart.modules.standing_orders import service

log = structlog.stdlib.get_logger()


@job_app.periodic(cron="7 * * * *")
@job_app.task(pass_context=True, queueing_lock="remind_of_standing_orders")
async def remind_of_standing_orders(context: JobContext, timestamp: int) -> None:
    await _for_each(context, service.list_to_remind, service.remind)


@job_app.periodic(cron="*/10 * * * *")
@job_app.task(pass_context=True, queueing_lock="place_standing_orders")
async def place_standing_orders(context: JobContext, timestamp: int) -> None:
    await _for_each(context, service.list_to_place, service.place)


async def _for_each(
    context: JobContext,
    list_waiting: Callable[[AsyncSession, datetime], Awaitable[Sequence[UUID]]],
    handle: Callable[[AsyncSession, UUID, datetime], Awaitable[None]],
) -> None:
    """One transaction each, so one customer's trouble does not stop the others. It is tried again
    at the next run.
    """
    sessions = sessions_of(context)
    async with sessions() as session:
        waiting = await list_waiting(session, utc_now())
    for standing_id in waiting:
        try:
            async with sessions() as session:
                await handle(session, standing_id, utc_now())
                await session.commit()
        except Exception as exc:
            # Only its type: a database error quotes the address it was about to write.
            log.error(
                "divimart.standing_orders.job_failed",
                standing_order_id=str(standing_id),
                error=type(exc).__name__,
            )
