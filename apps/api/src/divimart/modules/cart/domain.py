"""What a cart costs. Every amount is integer paise and comes from today's prices."""

from collections.abc import Sequence
from dataclasses import dataclass

from divimart.core.money import percent_of
from divimart.modules.catalog.service import SaleItem

MAX_QTY = 20


@dataclass(frozen=True)
class FeeRule:
    free_from_paise: int
    percent: int


@dataclass(frozen=True)
class CartLine:
    item: SaleItem
    qty: int
    seen_price_paise: int

    @property
    def total_paise(self) -> int:
        return self.item.price_paise * self.qty

    @property
    def price_changed(self) -> bool:
        return self.item.price_paise != self.seen_price_paise


@dataclass(frozen=True)
class PricedCart:
    lines: Sequence[CartLine]
    fee_rule: FeeRule

    @property
    def subtotal_paise(self) -> int:
        return sum(line.total_paise for line in self.lines)

    @property
    def cod_subtotal_paise(self) -> int:
        return sum(line.total_paise for line in self.lines if line.item.cod_eligible)

    @property
    def online_subtotal_paise(self) -> int:
        return self.subtotal_paise - self.cod_subtotal_paise

    @property
    def delivery_fee_paise(self) -> int:
        return delivery_fee_paise(self.subtotal_paise, self.fee_rule)

    @property
    def total_paise(self) -> int:
        return self.subtotal_paise + self.delivery_fee_paise

    @property
    def free_delivery_gap_paise(self) -> int:
        return max(0, self.fee_rule.free_from_paise - self.subtotal_paise)


def delivery_fee_paise(subtotal_paise: int, rule: FeeRule) -> int:
    if subtotal_paise >= rule.free_from_paise:
        return 0
    return percent_of(subtotal_paise, rule.percent)
