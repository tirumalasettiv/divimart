from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from types import MappingProxyType
from uuid import UUID

import structlog
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from uuid_utils.compat import uuid7

from divimart.core import app_settings, audit
from divimart.core.config import Settings
from divimart.core.db_types import OrderStatus
from divimart.core.errors import ApiError, InvalidTransition, NotFound
from divimart.core.security import Actor
from divimart.core.time import INDIA, utc_now
from divimart.core.types import SubstitutionPref
from divimart.modules.cart import service as cart_service
from divimart.modules.cart.domain import PricedCart
from divimart.modules.catalog import service as catalog
from divimart.modules.customers import service as customers
from divimart.modules.notifications import service as notifications
from divimart.modules.orders.domain import (
    NOT_PLACED,
    PaymentSplit,
    check_transition,
    split_payment,
)
from divimart.modules.orders.models import (
    CustomerOrder,
    OrderEvent,
    OrderItem,
    order_number_seq,
)
from divimart.modules.payments import service as payments
from divimart.modules.slots import service as slots
from divimart.modules.slots.models import DeliverySlot
from divimart.modules.zones.models import ServiceArea

log = structlog.stdlib.get_logger()

_PHONE_ORDER_TTL = timedelta(hours=24)
_DELIVERED = (OrderStatus.DELIVERED, OrderStatus.PARTIALLY_DELIVERED)
# Until one of these, somebody still has to pack, carry or pay for the order.
_OVER = (*_DELIVERED, OrderStatus.FAILED, OrderStatus.CANCELLED, OrderStatus.PAYMENT_EXPIRED)


class CartEmpty(ApiError):
    status, code = 409, "cart_empty"
    title_en = "Your cart is empty."
    title_te = "మీ కార్ట్ ఖాళీగా ఉంది."


class PriceChanged(ApiError):
    status, code = 409, "price_changed"
    title_en = "A price has changed. Please check the new total before you order."
    title_te = "ధర మారింది. ఆర్డర్ చేసే ముందు కొత్త మొత్తం చూడండి."


class CodNotAllowed(ApiError):
    status, code = 409, "cod_not_allowed"
    title_en = "Please pay for this order online."
    title_te = "ఈ ఆర్డర్‌కు ఆన్‌లైన్‌లో చెల్లించండి."


class PaymentClosed(ApiError):
    status, code = 409, "payment_closed"
    title_en = "This order can no longer be paid for. Please place a new one."
    title_te = "ఈ ఆర్డర్‌కు ఇక చెల్లించలేరు. కొత్త ఆర్డర్ చేయండి."


class OnlineCheckoutOff(ApiError):
    status, code = 409, "online_checkout_off"
    title_en = "Online payment is not working right now. Please try again later."
    title_te = "ఆన్‌లైన్ చెల్లింపు ప్రస్తుతం పనిచేయడం లేదు. కాసేపటి తర్వాత ప్రయత్నించండి."


class NothingToShorten(ApiError):
    status, code = 409, "not_fewer"
    title_en = "A short item can only go down from what is packed now."
    title_te = "తక్కువైన వస్తువు ఇప్పుడు ప్యాక్ చేసిన దానికంటే తగ్గాలి."


class SubstituteNotWanted(ApiError):
    status, code = 409, "substitute_not_wanted"
    title_en = "This customer wants a refund for this item, not something else."
    title_te = "ఈ వస్తువుకు కస్టమర్ డబ్బు తిరిగి కోరుకున్నారు, వేరేది కాదు."


class SubstituteNotSimilar(ApiError):
    status, code = 409, "substitute_not_similar"
    title_en = "Please choose an item of the same kind."
    title_te = "దయచేసి అదే రకమైన వస్తువును ఎంచుకోండి."


class TooLateToCancel(ApiError):
    status, code = 409, "slot_closed"
    title_en = "Orders for this delivery have closed, so it can't be cancelled any more."
    title_te = "ఈ డెలివరీకి ఆర్డర్లు ముగిశాయి, కాబట్టి ఇక రద్దు చేయలేరు."


@dataclass(frozen=True)
class SlottedOrder:
    order: CustomerOrder
    slot: DeliverySlot
    refunded_paise: int
    cod_due_paise: int

    @property
    def is_slot_open(self) -> bool:
        """An admin may close a delivery before its cutoff."""
        return self.slot.status == "open" and self.slot.cutoff_at > utc_now()

    @property
    def can_cancel(self) -> bool:
        return self.order.status is OrderStatus.CONFIRMED and self.is_slot_open


@dataclass(frozen=True)
class BookedOrder(SlottedOrder):
    payment_state: payments.PaymentState


@dataclass(frozen=True)
class SlotTotals:
    order_count: int
    paid_online_paise: int
    cod_due_paise: int


@dataclass(frozen=True)
class Quote:
    cart: PricedCart
    splits: Mapping[bool, PaymentSplit]
    """The ways this customer may pay, by `pay_all_online`."""
    substitution_default: SubstitutionPref


async def quote(session: AsyncSession, user_id: UUID) -> Quote:
    cart = await cart_service.get_cart(session, user_id)
    await cart_service.mark_prices_seen(session, user_id, cart)
    return await _quote(session, user_id, cart)


async def quote_items(
    session: AsyncSession, *, user_id: UUID, quantities: Mapping[UUID, int]
) -> Quote:
    """For items that are not in the customer's cart."""
    return await _quote(session, user_id, await cart_service.price(session, quantities))


async def _quote(session: AsyncSession, user_id: UUID, cart: PricedCart) -> Quote:
    return Quote(
        cart,
        await _payment_options(session, user_id, cart),
        await customers.substitution_default(session, user_id),
    )


async def _payment_options(
    session: AsyncSession, user_id: UUID, cart: PricedCart
) -> dict[bool, PaymentSplit]:
    choices = [True]
    if cart.cod_subtotal_paise and await customers.may_pay_on_delivery(session, user_id):
        choices.append(False)
    splits = {
        pay_all_online: split_payment(
            cod_subtotal_paise=cart.cod_subtotal_paise,
            online_subtotal_paise=cart.online_subtotal_paise,
            fee_paise=cart.delivery_fee_paise,
            pay_all_online=pay_all_online,
        )
        for pay_all_online in choices
    }
    if (await app_settings.load(session)).is_online_checkout_on:
        return splits
    return {choice: split for choice, split in splits.items() if split.online_paise == 0}


async def place_order(
    session: AsyncSession,
    settings: Settings,
    *,
    user_id: UUID,
    address_id: UUID,
    pay_all_online: bool,
    substitutions: Mapping[UUID, SubstitutionPref],
) -> SlottedOrder:
    """`substitutions` are by pack. Packs not named follow the customer's profile."""
    now = utc_now()
    slot = await slots.hold_open_slot(session, now)
    cart = await cart_service.get_cart(session, user_id)
    if any(line.price_changed for line in cart.lines):
        raise PriceChanged
    placed = await _place(
        session,
        now,
        slot,
        cart,
        user_id=user_id,
        address_id=address_id,
        pay_all_online=pay_all_online,
        pay_before=now + timedelta(minutes=settings.payment_pending_ttl_minutes),
        staff=None,
        substitutions=substitutions,
    )
    await cart_service.clear_cart(session, user_id)
    return placed


async def place_by_phone(
    session: AsyncSession,
    *,
    actor: Actor,
    user_id: UUID,
    address_id: UUID,
    quantities: Mapping[UUID, int],
    pay_all_online: bool,
) -> SlottedOrder:
    """An admin orders for a customer who called, under the same rules as in the app.

    The customer gets a text to pay the online part, and has until the next day or the cutoff.
    """
    now = utc_now()
    slot = await slots.hold_open_slot(session, now)
    cart = await cart_service.price(session, quantities)
    placed = await _place(
        session,
        now,
        slot,
        cart,
        user_id=user_id,
        address_id=address_id,
        pay_all_online=pay_all_online,
        pay_before=min(now + _PHONE_ORDER_TTL, slot.cutoff_at),
        staff=actor,
    )
    order = placed.order
    audit.record(
        session,
        actor=actor,
        action="order.placed_by_phone",
        entity="customer_order",
        entity_id=order.id,
        after={"total_paise": order.total_paise, "pay_all_online": pay_all_online},
    )
    await _ask_for_payment(session, order)
    return placed


async def place_weekly(
    session: AsyncSession,
    *,
    user_id: UUID,
    address_id: UUID,
    quantities: Mapping[UUID, int],
    pay_all_online: bool,
) -> SlottedOrder:
    """From a customer's standing order, while nobody is looking at a screen. An online part is paid
    through the link in a text, until the cutoff. A customer who may not pay in cash any more gets
    that link for the whole order, and while online payment is off, what may be paid in cash is.
    """
    now = utc_now()
    slot = await slots.hold_open_slot(session, now)
    cart = await cart_service.price(session, quantities)
    options = list(await _payment_options(session, user_id, cart))
    if pay_all_online not in options and options:
        [pay_all_online] = options
    placed = await _place(
        session,
        now,
        slot,
        cart,
        user_id=user_id,
        address_id=address_id,
        pay_all_online=pay_all_online,
        pay_before=slot.cutoff_at,
        staff=None,
    )
    audit.record(
        session,
        actor=None,
        action="order.placed_weekly",
        entity="customer_order",
        entity_id=placed.order.id,
        after={"total_paise": placed.order.total_paise},
    )
    await _ask_for_payment(session, placed.order)
    return placed


async def _ask_for_payment(session: AsyncSession, order: CustomerOrder) -> None:
    if order.status is not OrderStatus.PENDING_PAYMENT:
        return
    await notifications.queue(
        session,
        user_id=order.user_id,
        template="payment_link",
        event=order.id,
        order_number=order.order_number,
        online_paise=order.online_payable_paise,
        order_id=str(order.id),
    )


async def _place(
    session: AsyncSession,
    now: datetime,
    slot: DeliverySlot,
    cart: PricedCart,
    *,
    user_id: UUID,
    address_id: UUID,
    pay_all_online: bool,
    pay_before: datetime,
    staff: Actor | None,
    substitutions: Mapping[UUID, SubstitutionPref] = MappingProxyType({}),
) -> SlottedOrder:
    placed = await customers.get_address(session, user_id, address_id)
    if not cart.lines:
        raise CartEmpty
    split = (await _payment_options(session, user_id, cart)).get(pay_all_online)
    if split is None:
        is_online_on = (await app_settings.load(session)).is_online_checkout_on
        raise CodNotAllowed if is_online_on else OnlineCheckoutOff

    usual_wish = await customers.substitution_default(session, user_id)
    order_id = uuid7()
    await catalog.reserve_stock(session, order_id, [(line.item, line.qty) for line in cart.lines])
    waits_for_payment = split.online_paise > 0
    order = CustomerOrder(
        id=order_id,
        order_number=await _next_order_number(session, now),
        user_id=user_id,
        slot_id=slot.id,
        status=OrderStatus.PENDING_PAYMENT if waits_for_payment else OrderStatus.CONFIRMED,
        pay_all_online=pay_all_online,
        address_snapshot={
            "recipient_name": placed.address.recipient_name,
            "recipient_mobile_e164": placed.address.recipient_mobile_e164,
            "line1": placed.address.line1,
            "landmark": placed.address.landmark,
            "village_en": placed.area.village_en,
            "village_te": placed.area.village_te,
            "town": placed.area.town,
            "pincode": placed.area.pincode,
            "route_code": placed.area.route_code,
        },
        subtotal_paise=cart.subtotal_paise,
        delivery_fee_paise=cart.delivery_fee_paise,
        total_paise=cart.total_paise,
        online_payable_paise=split.online_paise,
        cod_payable_paise=split.cod_paise,
        payment_expires_at=pay_before if waits_for_payment else None,
        placed_by_staff_id=staff.user_id if staff else None,
        created_at=now,
        items=[
            OrderItem(
                variant_id=line.item.variant_id,
                name_en=line.item.name_en,
                name_te=line.item.name_te,
                pack_label_en=line.item.pack_label_en,
                pack_label_te=line.item.pack_label_te,
                unit_price_paise=line.item.price_paise,
                mrp_paise=line.item.mrp_paise,
                cod_eligible=line.item.cod_eligible,
                ordered_qty=line.qty,
                substitution_pref=substitutions.get(line.item.variant_id, usual_wish),
            )
            for line in cart.lines
        ],
    )
    session.add(order)
    await session.flush()
    actor_id = staff.user_id if staff else user_id
    session.add(OrderEvent(order_id=order.id, status=order.status, actor_id=actor_id))
    payments.create_for_order(
        session, order_id=order.id, online_paise=split.online_paise, cod_paise=split.cod_paise
    )
    if not waits_for_payment:
        await _announce(session, order, slot)
    return SlottedOrder(order, slot, refunded_paise=0, cod_due_paise=split.cod_paise)


async def list_orders(
    session: AsyncSession, user_id: UUID, *, cursor: UUID | None, limit: int
) -> tuple[Sequence[SlottedOrder], UUID | None]:
    query = (
        _with_slot()
        .where(CustomerOrder.user_id == user_id)
        .order_by(CustomerOrder.id.desc())
        .limit(limit + 1)
    )
    if cursor:
        query = query.where(CustomerOrder.id < cursor)
    found = [SlottedOrder(*row) for row in await session.execute(query)]
    page = found[:limit]
    return page, page[-1].order.id if len(found) > limit else None


async def get_order(session: AsyncSession, user_id: UUID, order_id: UUID) -> SlottedOrder:
    row = (
        await session.execute(
            _with_slot().where(CustomerOrder.id == order_id, CustomerOrder.user_id == user_id)
        )
    ).one_or_none()
    if row is None:
        raise NotFound
    return SlottedOrder(*row)


async def cancel_order(session: AsyncSession, *, actor: Actor, order_id: UUID) -> SlottedOrder:
    """Until the cutoff. Gives the stock back, refunds what was paid online and drops the cash."""
    found = await get_order(session, actor.user_id, order_id)
    try:
        # The slot before the order, as the closing job does, so the two cannot deadlock.
        slot = await slots.hold_open_slot(session, utc_now())
    except slots.SlotClosed as exc:
        raise TooLateToCancel from exc
    if found.order.slot_id != slot.id:
        raise TooLateToCancel
    order = found.order
    await session.refresh(order, ["status"], with_for_update=True)
    _move(session, order, OrderStatus.CANCELLED, actor)
    await catalog.release_stock(session, order.id, _quantities(order.items))
    await payments.void_cod(session, order.id)
    refunded = await payments.refund_rest(
        session, actor=actor, order_id=order.id, reason="cancellation"
    )
    audit.record(
        session,
        actor=actor,
        action="order.cancelled",
        entity="customer_order",
        entity_id=order.id,
        after={"refunded_paise": refunded},
    )
    await notifications.queue(
        session,
        user_id=order.user_id,
        template="order_cancelled",
        event=order.id,
        order_number=order.order_number,
        refund_paise=refunded,
    )
    await session.flush()
    return await get_order(session, actor.user_id, order_id)


async def search_orders(
    session: AsyncSession,
    *,
    slot_id: UUID | None,
    area: ServiceArea | None,
    payment_state: payments.PaymentState | None,
    customer_id: UUID | None,
    mobile_last4: str | None,
    account_ids: Collection[UUID],
    cursor: UUID | None,
    limit: int,
) -> tuple[Sequence[BookedOrder], UUID | None]:
    """The orders book, newest first. `account_ids` are the accounts `mobile_last4` belongs to; the
    recipient's number, kept on the order, is searched here.
    """
    snapshot = CustomerOrder.address_snapshot
    query = _booked().order_by(CustomerOrder.id.desc()).limit(limit + 1)
    if slot_id:
        query = query.where(CustomerOrder.slot_id == slot_id)
    if area:
        query = query.where(
            snapshot["pincode"].astext == area.pincode,
            snapshot["village_en"].astext == area.village_en,
        )
    if payment_state:
        query = query.where(payments.state_of(CustomerOrder.id) == payment_state)
    if customer_id:
        query = query.where(CustomerOrder.user_id == customer_id)
    if mobile_last4:
        query = query.where(
            or_(
                CustomerOrder.user_id.in_(account_ids),
                func.right(snapshot["recipient_mobile_e164"].astext, 4) == mobile_last4,
            )
        )
    if cursor:
        query = query.where(CustomerOrder.id < cursor)
    found = [BookedOrder(*row) for row in await session.execute(query)]
    page = found[:limit]
    return page, page[-1].order.id if len(found) > limit else None


async def get_booked(session: AsyncSession, order_id: UUID) -> BookedOrder:
    """Any customer's order, for an admin."""
    row = (await session.execute(_booked().where(CustomerOrder.id == order_id))).one_or_none()
    if row is None:
        raise NotFound
    return BookedOrder(*row)


async def list_cod_failures(session: AsyncSession, user_id: UUID) -> Sequence[BookedOrder]:
    """Orders whose cash was not collected at the door. Information for the admin: no code acts on
    it.
    """
    rows = await session.execute(
        _booked()
        .where(CustomerOrder.user_id == user_id, payments.cod_failed(CustomerOrder.id))
        .order_by(CustomerOrder.id.desc())
    )
    return [BookedOrder(*row) for row in rows]


async def list_events(session: AsyncSession, order_id: UUID) -> Sequence[OrderEvent]:
    return (
        await session.scalars(
            select(OrderEvent).where(OrderEvent.order_id == order_id).order_by(OrderEvent.id)
        )
    ).all()


async def slot_totals(session: AsyncSession, slot_id: UUID) -> SlotTotals:
    """An order with an online part is placed only once that part is paid, so its online amount is
    money received.
    """
    count, online, cod = (
        await session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(CustomerOrder.online_payable_paise), 0),
                func.coalesce(func.sum(CustomerOrder.cod_payable_paise), 0),
            ).where(CustomerOrder.slot_id == slot_id, CustomerOrder.status.not_in(NOT_PLACED))
        )
    ).one()
    return SlotTotals(count, int(online), int(cod))


async def hold_for_payment(session: AsyncSession, user_id: UUID, order_id: UUID) -> CustomerOrder:
    """The order, locked so it cannot expire while its payment is being set up."""
    order = await session.scalar(
        select(CustomerOrder)
        .where(CustomerOrder.id == order_id, CustomerOrder.user_id == user_id)
        .with_for_update()
    )
    if order is None:
        raise NotFound
    if (
        order.status is not OrderStatus.PENDING_PAYMENT
        or order.payment_expires_at is None
        or order.payment_expires_at <= utc_now()
    ):
        raise PaymentClosed
    if not (await app_settings.load(session)).is_online_checkout_on:
        raise OnlineCheckoutOff
    return order


async def hold_order(session: AsyncSession, order_id: UUID) -> CustomerOrder:
    return (
        await session.scalars(
            select(CustomerOrder).where(CustomerOrder.id == order_id).with_for_update()
        )
    ).one()


async def hold_with_slot(
    session: AsyncSession, order_id: UUID
) -> tuple[CustomerOrder, DeliverySlot]:
    """For confirming a payment. The slot comes first and cannot close meanwhile: otherwise the
    closing job would miss this order, and it would stay behind, paid but never packed.
    """
    slot_id = (
        await session.scalars(select(CustomerOrder.slot_id).where(CustomerOrder.id == order_id))
    ).one()
    slot = await slots.hold_slot(session, slot_id)
    return await hold_order(session, order_id), slot


async def confirm_paid(session: AsyncSession, order: CustomerOrder, slot: DeliverySlot) -> bool:
    """Called only for a payment the provider's webhook reported. False if it came too late.

    A payment started before the cutoff still counts, so the order joins the slot that has closed.
    """
    if order.status is OrderStatus.PAYMENT_EXPIRED:
        if slot.status != "open" or slot.cutoff_at <= utc_now():
            return False
        lines = await session.execute(
            select(OrderItem.variant_id, OrderItem.ordered_qty).where(
                OrderItem.order_id == order.id
            )
        )
        if not await catalog.reserve_again(session, order.id, [(v, qty) for v, qty in lines]):
            return False
        await payments.restore_cod(session, order.id)
    elif order.status is not OrderStatus.PENDING_PAYMENT:
        return False
    _move(session, order, OrderStatus.CONFIRMED)
    if slot.status != "open":
        _move(session, order, OrderStatus.LOCKED)
    await _announce(session, order, slot)
    return True


async def lock_orders(session: AsyncSession, slot_id: UUID) -> None:
    orders = await session.scalars(
        select(CustomerOrder)
        .where(CustomerOrder.slot_id == slot_id, CustomerOrder.status == OrderStatus.CONFIRMED)
        .with_for_update()
    )
    for order in orders:
        _move(session, order, OrderStatus.LOCKED)


async def expire_unpaid(session: AsyncSession, now: datetime) -> int:
    """Gives back the stock of orders nobody paid for. Skips any being paid for right now."""
    orders = (
        await session.scalars(
            select(CustomerOrder)
            .where(
                CustomerOrder.status == OrderStatus.PENDING_PAYMENT,
                CustomerOrder.payment_expires_at <= now,
            )
            .options(selectinload(CustomerOrder.items))
            .with_for_update(skip_locked=True)
        )
    ).all()
    await _hold_stock_of(session, [order.id for order in orders])
    for order in orders:
        _move(session, order, OrderStatus.PAYMENT_EXPIRED)
        await catalog.release_stock(session, order.id, _quantities(order.items))
        await payments.void_cod(session, order.id)
        await notifications.queue(
            session,
            user_id=order.user_id,
            template="payment_expired",
            event=order.id,
            order_number=order.order_number,
        )
    return len(orders)


@dataclass(frozen=True)
class PickLine:
    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    qty: int


async def pick_list(session: AsyncSession, slot_id: UUID) -> Sequence[PickLine]:
    """How many of each pack this delivery needs, less what was marked short."""
    qty = func.sum(func.coalesce(OrderItem.packed_qty, OrderItem.ordered_qty))
    labels = (
        OrderItem.variant_id,
        OrderItem.name_en,
        OrderItem.name_te,
        OrderItem.pack_label_en,
        OrderItem.pack_label_te,
    )
    rows = await session.execute(
        select(*labels, qty)
        .join(CustomerOrder, CustomerOrder.id == OrderItem.order_id)
        .where(CustomerOrder.slot_id == slot_id, CustomerOrder.status.not_in(NOT_PLACED))
        .group_by(*labels)
        .having(qty > 0)
        .order_by(OrderItem.name_en, OrderItem.pack_label_en)
    )
    return [PickLine(*row) for row in rows]


async def list_for_slot(session: AsyncSession, slot_id: UUID) -> Sequence[BookedOrder]:
    """Every order that is part of this delivery, by village and then by number."""
    rows = await session.execute(
        _booked()
        .where(CustomerOrder.slot_id == slot_id, CustomerOrder.status.not_in(NOT_PLACED))
        .order_by(CustomerOrder.address_snapshot["village_en"].astext, CustomerOrder.order_number)
    )
    return [BookedOrder(*row) for row in rows]


async def list_booked(
    session: AsyncSession, order_ids: Collection[UUID]
) -> Mapping[UUID, BookedOrder]:
    rows = await session.execute(_booked().where(CustomerOrder.id.in_(order_ids)))
    return {row[0].id: BookedOrder(*row) for row in rows}


async def list_substitutes(
    session: AsyncSession, order_id: UUID, item_id: UUID
) -> Sequence[catalog.SaleItem]:
    """What could be sent in place of this item, at the price the customer would pay for it. None
    if the customer wants a refund instead.
    """
    items = {item.id: item for item in (await get_booked(session, order_id)).order.items}
    if item_id not in items:
        raise NotFound
    item = items[item_id]
    if item.substitution_pref != "replace_similar":
        return []
    return [
        replace(found, price_paise=min(found.price_paise, item.unit_price_paise))
        for found in await catalog.list_similar(session, item.variant_id)
        if found.cod_eligible is item.cod_eligible
    ]


async def mark_short(
    session: AsyncSession,
    *,
    actor: Actor,
    order_id: UUID,
    packed: Mapping[UUID, int],
    substitutes: Mapping[UUID, UUID],
) -> None:
    """Some of an order could not be packed. `substitutes` names the pack to send in place of an
    item. What is not replaced, and what a cheaper substitute saves, is refunded if it was prepaid
    and taken off what is due if not. An order with nothing left is cancelled and refunded in full,
    fee included.
    """
    order = await _hold_with_items(session, order_id)
    if order.status is not OrderStatus.LOCKED:
        raise InvalidTransition
    items = {item.id: item for item in order.items}
    if not packed.keys() <= items.keys():
        raise NotFound
    before = {str(item_id): items[item_id].final_qty for item_id in packed}
    missing = []
    for item_id, qty in packed.items():
        item = items[item_id]
        if qty >= item.final_qty:
            raise NothingToShorten
        missing.append((item, item.final_qty - qty))
        item.packed_qty = qty
    sent_instead = await _substitutes(session, missing, substitutes)
    audit.record(
        session,
        actor=actor,
        action="order.items_short",
        entity="customer_order",
        entity_id=order.id,
        before=before,
        after={str(item_id): qty for item_id, qty in packed.items()}
        | {f"substitute_for_{item_id}": str(pack) for item_id, pack in substitutes.items()},
    )
    if sent_instead or any(item.final_qty for item in order.items):
        # What is sent instead counts against what is missing, and never costs more.
        change = [*missing, *((item, -item.ordered_qty) for item in sent_instead)]
        refunded = await _give_back(session, order, change, actor=actor, reason="short_item")
        # Only now, because saving an item already locks its pack, and packs come after the payment.
        await catalog.hold_stock(session, [item.variant_id for item in sent_instead])
        order.items.extend(sent_instead)
        await catalog.reserve_packs(session, order.id, _quantities(sent_instead))
    else:
        refunded = await payments.refund_rest(
            session, actor=actor, order_id=order.id, reason="short_item"
        )
        await payments.void_cod(session, order.id)
        await _take_off_shelf(session, order)
        _move(session, order, OrderStatus.CANCELLED, actor)
    due = await session.scalar(
        select(payments.cod_due_of(CustomerOrder.id)).where(CustomerOrder.id == order.id)
    )
    await notifications.queue(
        session,
        user_id=order.user_id,
        template="item_replaced" if sent_instead else "short_item",
        # How many are missing so far. It only grows, so every change has its own text.
        event=f"{order.id}:{sum(item.ordered_qty - item.final_qty for item in order.items)}",
        order_number=order.order_number,
        refund_paise=refunded,
        cod_paise=int(due or 0),
    )


async def _substitutes(
    session: AsyncSession, missing: Sequence[tuple[OrderItem, int]], wanted: Mapping[UUID, UUID]
) -> list[OrderItem]:
    """One pack for each missing one, for no more than that one cost."""
    if not wanted.keys() <= {item.id for item, _ in missing}:
        raise NotFound
    on_sale = await catalog.get_sale_items(session, wanted.values())
    shelves = await catalog.categories_of(
        session, {*wanted.values(), *(item.variant_id for item, _ in missing)}
    )
    sent_instead = []
    for item, qty in missing:
        if item.id not in wanted:
            continue
        if item.substitution_pref != "replace_similar":
            raise SubstituteNotWanted
        pack = on_sale.get(wanted[item.id])
        if pack is None:
            raise NotFound
        if (
            pack.variant_id == item.variant_id
            or shelves[pack.variant_id].id != shelves[item.variant_id].id
            # Or it would have to be paid for in another way than the item it replaces.
            or pack.cod_eligible is not item.cod_eligible
        ):
            raise SubstituteNotSimilar
        sent_instead.append(
            OrderItem(
                order_id=item.order_id,
                variant_id=pack.variant_id,
                name_en=pack.name_en,
                name_te=pack.name_te,
                pack_label_en=pack.pack_label_en,
                pack_label_te=pack.pack_label_te,
                unit_price_paise=min(pack.price_paise, item.unit_price_paise),
                mrp_paise=pack.mrp_paise,
                cod_eligible=pack.cod_eligible,
                ordered_qty=qty,
                # Nobody was asked about a substitute for the substitute.
                substitution_pref="refund",
                substitute_for_item_id=item.id,
            )
        )
    return sent_instead


async def pack(session: AsyncSession, *, actor: Actor, order_id: UUID) -> None:
    order = await _hold_with_items(session, order_id)
    _move(session, order, OrderStatus.PACKED, actor)
    for item in order.items:
        item.packed_qty = item.final_qty
    await _take_off_shelf(session, order)


async def pack_all(session: AsyncSession, *, actor: Actor, slot_id: UUID) -> int:
    waiting = await session.scalars(
        select(CustomerOrder.id)
        .where(CustomerOrder.slot_id == slot_id, CustomerOrder.status == OrderStatus.LOCKED)
        .order_by(CustomerOrder.id)
        .with_for_update()
    )
    order_ids = waiting.all()
    await _hold_stock_of(session, order_ids)
    for order_id in order_ids:
        await pack(session, actor=actor, order_id=order_id)
    return len(order_ids)


async def send_out(session: AsyncSession, *, actor: Actor, order_id: UUID) -> CustomerOrder:
    order = await hold_order(session, order_id)
    _move(session, order, OrderStatus.OUT_FOR_DELIVERY, actor)
    return order


async def hand_over(
    session: AsyncSession, *, actor: Actor, order_id: UUID, rejected: Mapping[UUID, int]
) -> int:
    """The customer took the order, without the rejected items. Returns the cash now due."""
    order = await _hold_with_items(session, order_id)
    items = {item.id: item for item in order.items}
    if not rejected.keys() <= items.keys() or any(
        qty > items[item_id].final_qty for item_id, qty in rejected.items()
    ):
        raise NotFound
    returned = [(items[item_id], qty) for item_id, qty in rejected.items()]
    target = OrderStatus.PARTIALLY_DELIVERED if rejected else OrderStatus.DELIVERED
    _move(session, order, target, actor)
    for item in order.items:
        item.accepted_qty = item.final_qty - rejected.get(item.id, 0)
    await _give_back(session, order, returned, actor=actor, reason="door_rejection")
    await session.flush()
    due = await session.scalar(
        select(payments.cod_due_of(CustomerOrder.id)).where(CustomerOrder.id == order.id)
    )
    return int(due or 0)


async def fail_delivery(session: AsyncSession, *, actor: Actor, order_id: UUID) -> int:
    """Nobody took it. Everything prepaid goes back, fee included. Returns how much."""
    order = await _hold_with_items(session, order_id)
    _move(session, order, OrderStatus.FAILED, actor)
    for item in order.items:
        item.accepted_qty = 0
    await payments.settle_cod(session, order.id, was_collected=False)
    return await payments.refund_rest(
        session, actor=actor, order_id=order.id, reason="failed_delivery"
    )


def is_prepaid(order: CustomerOrder, item: OrderItem) -> bool:
    return order.pay_all_online or not item.cod_eligible


async def _hold_with_items(session: AsyncSession, order_id: UUID) -> CustomerOrder:
    order = await session.scalar(
        select(CustomerOrder)
        .where(CustomerOrder.id == order_id)
        .options(selectinload(CustomerOrder.items))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFound
    return order


async def _give_back(
    session: AsyncSession,
    order: CustomerOrder,
    missing: Sequence[tuple[OrderItem, int]],
    *,
    actor: Actor,
    reason: payments.RefundReason,
) -> int:
    """Refunds prepaid items and takes cash items off what is due. The fee stays as it was."""
    prepaid = sum(i.unit_price_paise * qty for i, qty in missing if is_prepaid(order, i))
    cash = sum(i.unit_price_paise * qty for i, qty in missing if not is_prepaid(order, i))
    refunded = 0
    if prepaid:
        refunded = await payments.refund_up_to(
            session, actor=actor, order_id=order.id, amount_paise=prepaid, reason=reason
        )
    await payments.reduce_cod(session, order.id, cash)
    await session.flush()
    return refunded


async def _hold_stock_of(session: AsyncSession, order_ids: Collection[UUID]) -> None:
    """Before changing the stock of several orders at once. Everyone takes packs in the same order,
    so a customer who is ordering the same things only has to wait.
    """
    variant_ids = await session.scalars(
        select(OrderItem.variant_id).where(OrderItem.order_id.in_(order_ids)).distinct()
    )
    await catalog.hold_stock(session, variant_ids.all())


async def _take_off_shelf(session: AsyncSession, order: CustomerOrder) -> None:
    await catalog.pack_stock(
        session,
        order.id,
        [(item.variant_id, item.ordered_qty, item.final_qty) for item in order.items],
    )


@dataclass(frozen=True)
class DeliveredLine:
    order: CustomerOrder
    item: OrderItem
    delivered_at: datetime

    @property
    def total_paise(self) -> int:
        return self.item.unit_price_paise * self.item.final_qty

    @property
    def is_prepaid(self) -> bool:
        return is_prepaid(self.order, self.item)


async def get_delivered_line(session: AsyncSession, item_id: UUID) -> DeliveredLine:
    """An item the customer was given. Not found if it was never handed over."""
    row = (
        await session.execute(
            select(CustomerOrder, OrderItem, OrderEvent.created_at)
            .join(OrderItem, OrderItem.order_id == CustomerOrder.id)
            .join(OrderEvent, OrderEvent.order_id == CustomerOrder.id)
            .where(
                OrderItem.id == item_id,
                OrderItem.accepted_qty > 0,
                OrderEvent.status.in_(_DELIVERED),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFound
    return DeliveredLine(*row)


async def orders_of_items(session: AsyncSession, item_ids: Collection[UUID]) -> set[UUID]:
    return set(await session.scalars(select(OrderItem.order_id).where(OrderItem.id.in_(item_ids))))


async def items_in_slot(
    session: AsyncSession, slot_id: UUID, item_ids: Collection[UUID]
) -> set[UUID]:
    return set(
        await session.scalars(
            select(OrderItem.id)
            .join(CustomerOrder, CustomerOrder.id == OrderItem.order_id)
            .where(CustomerOrder.slot_id == slot_id, OrderItem.id.in_(item_ids))
        )
    )


async def last_delivered(session: AsyncSession, user_id: UUID) -> Mapping[UUID, int]:
    """What the customer had last time, as ordered. Empty if nothing was ever delivered."""
    order = await session.scalar(
        select(CustomerOrder)
        .where(CustomerOrder.user_id == user_id, CustomerOrder.status.in_(_DELIVERED))
        .order_by(CustomerOrder.id.desc())
        .limit(1)
        .options(selectinload(CustomerOrder.items))
    )
    if order is None:
        return {}
    return {
        item.variant_id: item.ordered_qty
        for item in order.items
        if item.substitute_for_item_id is None
    }


async def has_unfinished(session: AsyncSession, user_id: UUID) -> bool:
    found = await session.scalar(
        select(CustomerOrder.id)
        .where(CustomerOrder.user_id == user_id, CustomerOrder.status.not_in(_OVER))
        .limit(1)
    )
    return found is not None


async def forget_customer(session: AsyncSession, user_id: UUID) -> None:
    """Takes the person out of their orders. Items, amounts and the village stay for the books."""
    for order in await session.scalars(
        select(CustomerOrder).where(CustomerOrder.user_id == user_id)
    ):
        order.address_snapshot = order.address_snapshot | {
            "recipient_name": "-",
            "recipient_mobile_e164": "",
            "line1": "-",
            "landmark": None,
        }


async def remind_to_order(session: AsyncSession, now: datetime) -> None:
    """One text, the evening before the cutoff, to customers with a full cart and no order."""
    slot = await slots.current_slot(session)
    if not timedelta(0) < slot.cutoff_at - now <= timedelta(days=1):
        return
    ordered = await session.scalars(
        select(CustomerOrder.user_id).where(
            CustomerOrder.slot_id == slot.id,
            # Waiting to be paid counts: that customer has been sent a link for it.
            CustomerOrder.status.not_in(NOT_PLACED - {OrderStatus.PENDING_PAYMENT}),
        )
    )
    for user_id in await cart_service.users_with_items(session) - set(ordered):
        await notifications.queue(
            session,
            user_id=user_id,
            template="cutoff_reminder",
            event=f"{slot.id}:{user_id}",
            delivery_date=slot.delivery_date.isoformat(),
        )


def _with_slot() -> Select[CustomerOrder, DeliverySlot, int, int]:
    return (
        select(
            CustomerOrder,
            DeliverySlot,
            payments.refunded_of(CustomerOrder.id),
            payments.cod_due_of(CustomerOrder.id),
        )
        .join(DeliverySlot, DeliverySlot.id == CustomerOrder.slot_id)
        .options(selectinload(CustomerOrder.items))
    )


def _booked() -> Select[CustomerOrder, DeliverySlot, int, int, payments.PaymentState]:
    return _with_slot().add_columns(payments.state_of(CustomerOrder.id))


def _quantities(items: Sequence[OrderItem]) -> list[tuple[UUID, int]]:
    return [(item.variant_id, item.ordered_qty) for item in items]


def _move(
    session: AsyncSession, order: CustomerOrder, target: OrderStatus, actor: Actor | None = None
) -> None:
    check_transition(order.status, target)
    order.status = target
    session.add(
        OrderEvent(order_id=order.id, status=target, actor_id=actor.user_id if actor else None)
    )


async def _next_order_number(session: AsyncSession, now: datetime) -> str:
    number = await session.scalar(select(order_number_seq.next_value()))
    return f"DM-{now.astimezone(INDIA):%y%m}-{number:05d}"


async def _announce(session: AsyncSession, order: CustomerOrder, slot: DeliverySlot) -> None:
    await notifications.queue(
        session,
        user_id=order.user_id,
        template="order_confirmed",
        event=order.id,
        order_number=order.order_number,
        delivery_date=slot.delivery_date.isoformat(),
        online_paise=order.online_payable_paise,
        cod_paise=order.cod_payable_paise,
    )
