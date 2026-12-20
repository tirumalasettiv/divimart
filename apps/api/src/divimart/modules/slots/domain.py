"""The weekly schedule: which delivery an order placed now would join."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from divimart.core.time import INDIA


@dataclass(frozen=True)
class Schedule:
    cutoff_weekday: int
    cutoff_time: time
    delivery_weekday: int
    holidays: Collection[date] = ()


@dataclass(frozen=True)
class Week:
    week_start: date
    cutoff_at: datetime
    delivery_date: date


def next_week(now: datetime, schedule: Schedule, *, after: date | None = None) -> Week:
    """The first week whose cutoff is still ahead and whose delivery day is not a holiday.

    `after` is the week that has just closed. It must not open again, even when it closed early.
    """
    today = now.astimezone(INDIA).date()
    monday = today - timedelta(days=today.weekday())
    if after:
        monday = max(monday, after + timedelta(days=7))
    while True:
        cutoff_day = monday + timedelta(days=schedule.cutoff_weekday)
        cutoff_at = datetime.combine(cutoff_day, schedule.cutoff_time, INDIA).astimezone(UTC)
        delivery_date = monday + timedelta(days=schedule.delivery_weekday)
        if cutoff_at > now and delivery_date not in schedule.holidays:
            return Week(monday, cutoff_at, delivery_date)
        monday += timedelta(days=7)
