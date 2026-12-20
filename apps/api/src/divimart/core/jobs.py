"""Background jobs, stored in Postgres so a job and the change that caused it commit together."""

from typing import cast

from procrastinate import App, JobContext, PsycopgConnector
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import idempotency
from divimart.core.config import Settings
from divimart.core.db import SessionFactory, driver_connection

# Holds the tasks only. The worker gives it real connections, and the API adds jobs
# through the request's session.
job_app = App(connector=PsycopgConnector())


async def defer(session: AsyncSession, task_name: str, **arguments: str) -> None:
    """Queue a job in this session's transaction, by name so a service need not import its tasks.

    Arguments are stored and logged: ids only, never a phone number or a code.
    """
    connection = await driver_connection(session)
    await job_app.configure_task(task_name, connection=connection).defer_async(**arguments)


def sessions_of(context: JobContext) -> SessionFactory:
    return cast(SessionFactory, context.additional_context["sessions"])


def settings_of(context: JobContext) -> Settings:
    return cast(Settings, context.additional_context["settings"])


@job_app.periodic(cron="17 * * * *")
@job_app.task(pass_context=True, queueing_lock="delete_expired_idempotency_keys")
async def delete_expired_idempotency_keys(context: JobContext, timestamp: int) -> None:
    async with sessions_of(context)() as session:
        await idempotency.delete_expired(session)
        await session.commit()
