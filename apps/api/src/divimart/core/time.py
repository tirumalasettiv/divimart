"""Time is UTC everywhere. India time is used only for the weekly schedule and for text."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

INDIA = ZoneInfo("Asia/Kolkata")

_WEEKDAYS_TE = ("సోమ", "మంగళ", "బుధ", "గురు", "శుక్ర", "శని", "ఆది")
_MONTHS_TE = (
    "జన",
    "ఫిబ్ర",
    "మార్చి",
    "ఏప్రి",
    "మే",
    "జూన్",
    "జులై",
    "ఆగ",
    "సెప్టెం",
    "అక్టో",
    "నవం",
    "డిసెం",
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_day(day: date, language: str) -> str:
    """Sun 27 Dec"""
    if language == "te":
        return f"{_WEEKDAYS_TE[day.weekday()]} {day.day} {_MONTHS_TE[day.month - 1]}"
    return f"{day:%a} {day.day} {day:%b}"
