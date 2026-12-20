"""Pure rules: the schedule, the delivery fee, SMS amounts and order statuses."""

from datetime import UTC, date, datetime, time

import pytest

from divimart.core.db_types import OrderStatus
from divimart.core.errors import InvalidTransition
from divimart.core.money import format_rupees
from divimart.core.time import format_day
from divimart.modules.cart.domain import FeeRule, delivery_fee_paise
from divimart.modules.orders.domain import check_transition
from divimart.modules.slots.domain import Schedule, next_week

FRIDAY_5_PM = Schedule(cutoff_weekday=4, cutoff_time=time(17), delivery_weekday=6)


@pytest.mark.parametrize(
    ("now", "delivery"),
    [
        (datetime(2026, 12, 18, 11, 29, 59, tzinfo=UTC), date(2026, 12, 20)),
        (datetime(2026, 12, 18, 11, 30, tzinfo=UTC), date(2026, 12, 27)),
        (datetime(2026, 12, 20, 18, 29, tzinfo=UTC), date(2026, 12, 27)),
        # Already Monday in India while it is still Sunday in UTC.
        (datetime(2026, 12, 20, 18, 31, tzinfo=UTC), date(2026, 12, 27)),
    ],
    ids=["16:59:59 Friday", "17:00 Friday", "late Sunday", "Monday in India"],
)
def test_the_cutoff_decides_the_delivery_day(now: datetime, delivery: date) -> None:
    week = next_week(now, FRIDAY_5_PM)

    assert week.delivery_date == delivery
    assert (week.cutoff_at.weekday(), week.cutoff_at.time()) == (4, time(11, 30))


def test_a_holiday_moves_the_delivery_a_week() -> None:
    schedule = Schedule(4, time(17), 6, holidays=[date(2026, 12, 27)])

    week = next_week(datetime(2026, 12, 21, tzinfo=UTC), schedule)

    assert week.delivery_date == date(2027, 1, 3)


@pytest.mark.parametrize(
    ("subtotal", "fee"),
    [(30000, 0), (29999, 3000), (18500, 1850), (1005, 101), (1004, 100), (0, 0)],
)
def test_delivery_is_free_from_300_rupees_else_ten_percent(subtotal: int, fee: int) -> None:
    assert delivery_fee_paise(subtotal, FeeRule(free_from_paise=30000, percent=10)) == fee


@pytest.mark.parametrize(
    ("paise", "text"),
    [(0, "Rs 0"), (3450, "Rs 34.50"), (152500, "Rs 1,525"), (12345678, "Rs 1,23,456.78")],
)
def test_rupees_use_indian_grouping(paise: int, text: str) -> None:
    assert format_rupees(paise) == text


def test_days_are_named_in_both_languages() -> None:
    day = date(2026, 12, 27)

    assert (format_day(day, "en"), format_day(day, "te")) == ("Sun 27 Dec", "ఆది 27 డిసెం")


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (OrderStatus.CANCELLED, OrderStatus.CONFIRMED),
        (OrderStatus.PACKED, OrderStatus.CANCELLED),
        (OrderStatus.DELIVERED, OrderStatus.FAILED),
        (OrderStatus.PENDING_PAYMENT, OrderStatus.LOCKED),
    ],
)
def test_an_order_cannot_skip_or_undo_a_step(current: OrderStatus, target: OrderStatus) -> None:
    with pytest.raises(InvalidTransition):
        check_transition(current, target)
