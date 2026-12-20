"""How an order is paid for, and which status may follow which."""

from dataclasses import dataclass

from divimart.core.db_types import OrderStatus
from divimart.core.errors import InvalidTransition

_NEXT: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.PENDING_PAYMENT: frozenset({OrderStatus.CONFIRMED, OrderStatus.PAYMENT_EXPIRED}),
    # Paid for just after it expired, while the delivery is still open and the stock still there.
    OrderStatus.PAYMENT_EXPIRED: frozenset({OrderStatus.CONFIRMED}),
    OrderStatus.CONFIRMED: frozenset({OrderStatus.CANCELLED, OrderStatus.LOCKED}),
    # Cancelled only when not one item could be packed.
    OrderStatus.LOCKED: frozenset({OrderStatus.PACKED, OrderStatus.CANCELLED}),
    OrderStatus.PACKED: frozenset({OrderStatus.OUT_FOR_DELIVERY}),
    OrderStatus.OUT_FOR_DELIVERY: frozenset(
        {OrderStatus.DELIVERED, OrderStatus.PARTIALLY_DELIVERED, OrderStatus.FAILED}
    ),
}


# An order nobody paid for, or that was called off, is not part of the week's work.
NOT_PLACED = frozenset(
    {OrderStatus.PENDING_PAYMENT, OrderStatus.PAYMENT_EXPIRED, OrderStatus.CANCELLED}
)


def check_transition(current: OrderStatus, target: OrderStatus) -> None:
    if target not in _NEXT.get(current, frozenset()):
        raise InvalidTransition


@dataclass(frozen=True)
class PaymentSplit:
    online_paise: int
    cod_paise: int


def split_payment(
    *, cod_subtotal_paise: int, online_subtotal_paise: int, fee_paise: int, pay_all_online: bool
) -> PaymentSplit:
    """The delivery fee joins the online part, or the cash part when nothing is paid online."""
    if pay_all_online:
        return PaymentSplit(cod_subtotal_paise + online_subtotal_paise + fee_paise, 0)
    if online_subtotal_paise == 0:
        return PaymentSplit(0, cod_subtotal_paise + fee_paise)
    return PaymentSplit(online_subtotal_paise + fee_paise, cod_subtotal_paise)
