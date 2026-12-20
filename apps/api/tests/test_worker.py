import asyncio
import os
import signal

import pytest
from sqlalchemy import text

from divimart.core.config import Settings
from divimart.core.db import SessionFactory
from divimart.worker import run


@pytest.mark.parametrize("stop_signal", [signal.SIGTERM, signal.SIGINT])
async def test_the_worker_runs_until_it_is_told_to_stop(
    settings: Settings,
    sessions: SessionFactory,
    stop_signal: signal.Signals,
    caplog: pytest.LogCaptureFixture,
) -> None:
    worker = asyncio.create_task(run(settings))
    async with asyncio.timeout(10), sessions() as session:
        while not await session.scalar(text("SELECT count(*) FROM procrastinate_workers")):  # noqa: ASYNC110
            await asyncio.sleep(0.02)
    assert not worker.done()

    os.kill(os.getpid(), stop_signal)

    await asyncio.wait_for(worker, timeout=10)
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == []


async def test_the_worker_opens_the_first_delivery_by_itself(
    settings: Settings, sessions: SessionFactory
) -> None:
    worker = asyncio.create_task(run(settings))
    async with asyncio.timeout(20), sessions() as session:
        while not await session.scalar(text("SELECT count(*) FROM delivery_slot")):  # noqa: ASYNC110
            await asyncio.sleep(0.05)

    os.kill(os.getpid(), signal.SIGTERM)
    await asyncio.wait_for(worker, timeout=10)
