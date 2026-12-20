from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query

from divimart.core import idempotency
from divimart.core.deps import CUSTOMER, ActorDep, IdempotencyKey, SessionDep, SettingsDep
from divimart.core.errors import NotFound
from divimart.core.types import Page, SubstitutionPref
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.cart import service as cart_service
from divimart.modules.cart.router import cart_out
from divimart.modules.cart.schemas import CartOut
from divimart.modules.orders import service
from divimart.modules.orders.schemas import (
    OrderAddressOut,
    OrderIn,
    OrderItemOut,
    OrderOut,
    PaymentOptionOut,
    QuoteOut,
)

router = APIRouter(tags=["orders"], dependencies=[CUSTOMER])


def order_out(slotted: service.SlottedOrder) -> OrderOut:
    order, slot = slotted.order, slotted.slot
    return OrderOut(
        id=order.id,
        order_number=order.order_number,
        status=order.status,
        placed_at=order.created_at,
        cutoff_at=slot.cutoff_at,
        is_slot_open=slotted.is_slot_open,
        delivery_date=slot.delivery_date,
        payment_expires_at=order.payment_expires_at,
        subtotal_paise=order.subtotal_paise,
        delivery_fee_paise=order.delivery_fee_paise,
        total_paise=order.total_paise,
        online_payable_paise=order.online_payable_paise,
        cod_payable_paise=order.cod_payable_paise,
        cod_due_paise=slotted.cod_due_paise,
        refunded_paise=slotted.refunded_paise,
        can_cancel=slotted.can_cancel,
        address=OrderAddressOut.model_validate(order.address_snapshot),
        items=[
            OrderItemOut(
                id=item.id,
                variant_id=item.variant_id,
                name_en=item.name_en,
                name_te=item.name_te,
                pack_label_en=item.pack_label_en,
                pack_label_te=item.pack_label_te,
                ordered_qty=item.ordered_qty,
                final_qty=item.final_qty,
                unit_price_paise=item.unit_price_paise,
                line_total_paise=item.unit_price_paise * item.ordered_qty,
                substitution_pref=cast(SubstitutionPref, item.substitution_pref),
                substitute_for_item_id=item.substitute_for_item_id,
            )
            for item in order.items
        ],
    )


def quote_out(quote: service.Quote) -> QuoteOut:
    return QuoteOut(
        cart=cart_out(quote.cart),
        options=[
            PaymentOptionOut(
                pay_all_online=pay_all_online,
                online_payable_paise=split.online_paise,
                cod_payable_paise=split.cod_paise,
            )
            for pay_all_online, split in quote.splits.items()
        ],
        substitution_default=quote.substitution_default,
    )


@router.post("/checkout/quote", dependencies=[ACTIVE_ACCOUNT])
async def quote_checkout(session: SessionDep, actor: ActorDep) -> QuoteOut:
    quote = await service.quote(session, actor.user_id)
    await session.commit()
    return quote_out(quote)


@router.post("/cart/reorder-last", dependencies=[ACTIVE_ACCOUNT])
async def reorder_last(session: SessionDep, actor: ActorDep) -> CartOut:
    """Puts the last delivered order in the cart, at today's prices, in place of what was there.
    Items no longer sold are left out.
    """
    quantities = await service.last_delivered(session, actor.user_id)
    if not quantities:
        raise NotFound
    await cart_service.replace_cart(session, actor.user_id, quantities)
    await session.commit()
    return cart_out(await cart_service.get_cart(session, actor.user_id))


@router.post("/orders", status_code=201, dependencies=[ACTIVE_ACCOUNT])
async def place_order(
    session: SessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    key: IdempotencyKey,
    body: OrderIn,
) -> OrderOut:
    """Amounts are never taken from the request: prices, fee and split are worked out here."""

    async def work() -> OrderOut:
        placed = await service.place_order(
            session,
            settings,
            user_id=actor.user_id,
            address_id=body.address_id,
            pay_all_online=body.pay_all_online,
            substitutions={wish.variant_id: wish.pref for wish in body.substitutions},
        )
        return order_out(placed)

    order = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation="place_order",
        request=body,
        response_model=OrderOut,
        work=work,
    )
    await session.commit()
    return order


@router.get("/orders")
async def list_orders(
    session: SessionDep,
    actor: ActorDep,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[OrderOut]:
    orders, next_cursor = await service.list_orders(
        session, actor.user_id, cursor=cursor, limit=limit
    )
    return Page(
        items=[order_out(order) for order in orders],
        next_cursor=str(next_cursor) if next_cursor else None,
    )


@router.get("/orders/{order_id}")
async def get_order(session: SessionDep, actor: ActorDep, order_id: UUID) -> OrderOut:
    return order_out(await service.get_order(session, actor.user_id, order_id))


@router.post("/orders/{order_id}/cancel", dependencies=[ACTIVE_ACCOUNT])
async def cancel_order(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, order_id: UUID
) -> OrderOut:
    async def work() -> OrderOut:
        return order_out(await service.cancel_order(session, actor=actor, order_id=order_id))

    cancelled = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation=f"cancel_order:{order_id}",
        request=None,
        response_model=OrderOut,
        work=work,
    )
    await session.commit()
    return cancelled
