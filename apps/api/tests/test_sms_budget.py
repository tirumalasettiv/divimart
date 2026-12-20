"""Somebody making the shop send codes to numbers they earn from is noticed within minutes."""

from datetime import timedelta

import pytest
from httpx2 import AsyncClient

from divimart.core.db import SessionFactory
from divimart.core.time import utc_now
from divimart.modules.notifications import service
from tests.shop import Phone, execute, get_code


async def fill(sessions: SessionFactory, *, per_hour: int, hours: int, now: int) -> None:
    this_hour = utc_now().replace(minute=0, second=0, microsecond=0)
    counts = [(this_hour, now)]
    counts += [(this_hour - timedelta(hours=back), per_hour) for back in range(1, hours + 1)]
    for hour_at, count in counts:
        await execute(
            sessions,
            "INSERT INTO otp_hour (id, hour_at, sent_count) VALUES (uuidv7(), :at, :count)",
            at=hour_at,
            count=count,
        )


async def test_every_code_sent_is_counted(
    client: AsyncClient, phone: Phone, sessions: SessionFactory
) -> None:
    await get_code(client, "signup", "9876543210")
    await get_code(client, "signup", "9876543211")
    # Nobody has signed up with this number, so no text goes out.
    await get_code(client, "reset", "9876543212")

    rows = await execute(sessions, "SELECT sum(sent_count) FROM otp_hour")
    assert (len(phone.messages), rows[0][0]) == (2, 2)


@pytest.mark.parametrize(
    ("per_hour", "hours", "now", "is_alarm"),
    [
        (20, 168, 61, True),
        (20, 168, 60, False),
        # A new shop has no average yet, and a handful of codes is never an attack.
        (0, 0, 20, False),
        (0, 0, 21, True),
    ],
)
async def test_three_times_the_usual_codes_raise_an_alarm(
    sessions: SessionFactory,
    caplog: pytest.LogCaptureFixture,
    per_hour: int,
    hours: int,
    now: int,
    is_alarm: bool,
) -> None:
    await fill(sessions, per_hour=per_hour, hours=hours, now=now)

    async with sessions() as session:
        await service.check_otp_budget(session, utc_now())
        await session.commit()

    alarms = [r for r in caplog.records if "otp_budget_exceeded" in r.getMessage()]
    assert bool(alarms) is is_alarm


async def test_counts_older_than_a_week_are_forgotten(sessions: SessionFactory) -> None:
    await fill(sessions, per_hour=1, hours=200, now=1)

    async with sessions() as session:
        await service.check_otp_budget(session, utc_now())
        await session.commit()

    rows = await execute(sessions, "SELECT count(*) FROM otp_hour")
    assert rows[0][0] == 170


async def test_a_rush_at_the_end_of_an_hour_is_still_noticed(
    sessions: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """The check runs every ten minutes, so the last codes of an hour are seen in the next one."""
    await fill(sessions, per_hour=1, hours=168, now=500)

    async with sessions() as session:
        await service.check_otp_budget(session, utc_now() + timedelta(hours=1))
        await session.commit()

    assert any("otp_budget_exceeded" in r.getMessage() for r in caplog.records)
