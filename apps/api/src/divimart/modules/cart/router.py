from fastapi import APIRouter

from divimart.core.deps import CUSTOMER, ActorDep, SessionDep
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.cart import service
from divimart.modules.cart.domain import PricedCart
from divimart.modules.cart.schemas import CartIn, CartLineOut, CartOut

router = APIRouter(prefix="/cart", tags=["cart"], dependencies=[CUSTOMER])


def cart_out(cart: PricedCart) -> CartOut:
    return CartOut(
        lines=[
            CartLineOut(
                variant_id=line.item.variant_id,
                name_en=line.item.name_en,
                name_te=line.item.name_te,
                pack_label_en=line.item.pack_label_en,
                pack_label_te=line.item.pack_label_te,
                qty=line.qty,
                available_qty=line.item.available_qty,
                unit_price_paise=line.item.price_paise,
                line_total_paise=line.total_paise,
                previous_price_paise=line.seen_price_paise if line.price_changed else None,
                cod_eligible=line.item.cod_eligible,
            )
            for line in cart.lines
        ],
        item_count=sum(line.qty for line in cart.lines),
        subtotal_paise=cart.subtotal_paise,
        cod_subtotal_paise=cart.cod_subtotal_paise,
        online_subtotal_paise=cart.online_subtotal_paise,
        delivery_fee_paise=cart.delivery_fee_paise,
        total_paise=cart.total_paise,
        free_delivery_from_paise=cart.fee_rule.free_from_paise,
        free_delivery_gap_paise=cart.free_delivery_gap_paise,
        delivery_fee_percent=cart.fee_rule.percent,
    )


@router.get("")
async def get_cart(session: SessionDep, actor: ActorDep) -> CartOut:
    return cart_out(await service.get_cart(session, actor.user_id))


@router.put("", dependencies=[ACTIVE_ACCOUNT])
async def replace_cart(session: SessionDep, actor: ActorDep, body: CartIn) -> CartOut:
    quantities = {item.variant_id: item.qty for item in body.items}
    await service.replace_cart(session, actor.user_id, quantities)
    await session.commit()
    return cart_out(await service.get_cart(session, actor.user_id))
