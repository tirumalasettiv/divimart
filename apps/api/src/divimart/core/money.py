"""Money is integer paise. Never a float, not even halfway through a sum."""


def percent_of(amount_paise: int, percent: int) -> int:
    """Rounds half a paisa up."""
    return (amount_paise * percent + 50) // 100


def format_rupees(amount_paise: int) -> str:
    """For SMS: 152500 becomes "Rs 1,525" and 3450 becomes "Rs 34.50". Indian digit grouping."""
    rupees, paise = divmod(amount_paise, 100)
    digits = str(rupees)
    head, tail = digits[:-3], digits[-3:]
    while head:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return f"Rs {tail}" + (f".{paise:02d}" if paise else "")
