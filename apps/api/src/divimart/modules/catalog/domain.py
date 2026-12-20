"""Pure catalog rules: the price per kilo, and reading the owner's price list."""

import csv
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from io import StringIO
from typing import Literal

type Measure = Literal["kg", "l", "piece"]

# How many of each selling unit make one kilo, litre or piece.
_PER_MEASURE: dict[str, tuple[Measure, Decimal]] = {
    "g": ("kg", Decimal(1000)),
    "kg": ("kg", Decimal(1)),
    "ml": ("l", Decimal(1000)),
    "l": ("l", Decimal(1)),
    "piece": ("piece", Decimal(1)),
    "dozen": ("piece", Decimal(1) / Decimal(12)),
}
UNITS = tuple(_PER_MEASURE)


def price_per_measure(price_paise: int, unit: str, pack_qty: Decimal) -> tuple[int, Measure]:
    """1600 paise for 500 g is 3200 paise per kilo. Half a paisa rounds up."""
    measure, per = _PER_MEASURE[unit]
    exact = Decimal(price_paise) * per / pack_qty
    return int(exact.quantize(Decimal(1), ROUND_HALF_UP)), measure


COLUMNS = (
    "sku",
    "category",
    "product",
    "name_en",
    "name_te",
    "pack_en",
    "pack_te",
    "unit",
    "pack_qty",
    "mrp_rupees",
    "price_rupees",
    "stock",
)
MAX_ROWS = 2000


@dataclass(frozen=True)
class ImportRow:
    line: int
    sku: str
    category: str
    product: str
    name_en: str
    name_te: str
    pack_en: str
    pack_te: str
    unit: str
    pack_qty: Decimal
    mrp_paise: int
    price_paise: int
    stock: int


@dataclass
class ParsedImport:
    rows: list[ImportRow] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)
    """Line number and what is wrong there, as `column: problem`."""


def _paise(text: str) -> int:
    rupees = Decimal(text)
    paise = rupees * 100
    if not rupees.is_finite() or paise != paise.to_integral_value() or paise <= 0:
        raise InvalidOperation
    return int(paise)


def parse_import(text: str) -> ParsedImport:
    """Reads every line and reports every mistake, so the owner can correct them all at once."""
    parsed = ParsedImport()
    reader = csv.DictReader(StringIO(text.removeprefix("\ufeff")))
    missing = [name for name in COLUMNS if name not in (reader.fieldnames or ())]
    if missing:
        parsed.errors.append((1, f"missing columns: {', '.join(missing)}"))
        return parsed
    seen: set[str] = set()
    for line, raw in enumerate(reader, start=2):
        if line > MAX_ROWS + 1:
            parsed.errors.append((line, f"more than {MAX_ROWS} rows"))
            break
        row = {name: (raw[name] or "").strip() for name in COLUMNS}
        problems = _problems(row, seen)
        if problems:
            parsed.errors += [(line, problem) for problem in problems]
            continue
        seen.add(row["sku"])
        parsed.rows.append(
            ImportRow(
                line=line,
                sku=row["sku"],
                category=row["category"],
                product=row["product"],
                name_en=row["name_en"],
                name_te=row["name_te"],
                pack_en=row["pack_en"],
                pack_te=row["pack_te"],
                unit=row["unit"],
                pack_qty=Decimal(row["pack_qty"]),
                mrp_paise=_paise(row["mrp_rupees"]),
                price_paise=_paise(row["price_rupees"]),
                stock=int(row["stock"]),
            )
        )
    return parsed


def _problems(row: dict[str, str], seen: set[str]) -> Sequence[str]:
    problems = [f"{name}: empty" for name in COLUMNS if not row[name]]
    if problems:
        return problems
    if row["sku"] in seen:
        problems.append("sku: used twice in this file")
    if row["unit"] not in UNITS:
        problems.append(f"unit: use one of {', '.join(UNITS)}")
    try:
        pack_qty = Decimal(row["pack_qty"])
        if not pack_qty.is_finite() or pack_qty <= 0:
            raise InvalidOperation
    except InvalidOperation:
        problems.append("pack_qty: not a number above zero")
    amounts = {}
    for name in ("mrp_rupees", "price_rupees"):
        try:
            amounts[name] = _paise(row[name])
        except InvalidOperation:
            problems.append(f"{name}: not an amount in rupees")
    if len(amounts) == 2 and amounts["price_rupees"] > amounts["mrp_rupees"]:
        problems.append("price_rupees: above the MRP")
    if not (row["stock"].isascii() and row["stock"].isdigit()):
        problems.append("stock: not a whole number")
    return problems
