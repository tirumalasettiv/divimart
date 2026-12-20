"""The worker process: same image as the API, different command. It runs the queued jobs."""

import asyncio

import structlog
from procrastinate import PsycopgConnector

from divimart.core.config import Settings, get_settings
from divimart.core.db import create_engine, create_session_factory
from divimart.core.jobs import job_app
from divimart.core.logging import configure_logging
from divimart.modules.auth import tasks as auth_tasks
from divimart.modules.delivery import tasks as delivery_tasks
from divimart.modules.notifications import tasks as notification_tasks
from divimart.modules.orders import tasks as order_tasks
from divimart.modules.payments import tasks as payment_tasks
from divimart.modules.standing_orders import tasks as standing_order_tasks

# Importing them is what registers their jobs.
TASK_MODULES = (
    auth_tasks,
    delivery_tasks,
    notification_tasks,
    order_tasks,
    payment_tasks,
    standing_order_tasks,
)

log = structlog.stdlib.get_logger()


async def run(settings: Settings) -> None:
    """Runs until SIGINT or SIGTERM, then lets jobs in progress finish."""
    engine = create_engine(settings)
    conninfo = settings.database_url.get_secret_value().replace("+psycopg", "", 1)
    connector = PsycopgConnector(conninfo=conninfo, min_size=1, max_size=4)
    # Swapped in rather than copied: recurring jobs are queued through the app that declared them.
    with job_app.replace_connector(connector) as app:
        async with app.open_async():
            log.info("divimart.worker.started")
            await app.run_worker_async(
                concurrency=2,
                delete_jobs="successful",
                additional_context={
                    "sessions": create_session_factory(engine),
                    "settings": settings,
                },
            )
            log.info("divimart.worker.stopped")
    await engine.dispose()


if __name__ == "__main__":
    configure_logging(get_settings().log_level)
    asyncio.run(run(get_settings()))
