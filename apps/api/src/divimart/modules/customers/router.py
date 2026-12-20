from uuid import UUID

from fastapi import APIRouter

from divimart.core import idempotency
from divimart.core.deps import CUSTOMER, ActorDep, SessionDep
from divimart.modules.auth import service as auth
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.cart import service as cart
from divimart.modules.complaints import service as complaints
from divimart.modules.customers import service
from divimart.modules.customers.schemas import (
    AddressIn,
    AddressOut,
    DeleteAccountIn,
    MeOut,
    MeUpdate,
)
from divimart.modules.customers.service import ComplaintOpen, OrdersUnfinished, PlacedAddress
from divimart.modules.orders import service as orders
from divimart.modules.standing_orders import service as standing_orders
from divimart.modules.zones import service as zones
from divimart.modules.zones.schemas import ServiceAreaOut

router = APIRouter(prefix="/me", tags=["customers"], dependencies=[CUSTOMER])


def _address_out(placed: PlacedAddress) -> AddressOut:
    address = placed.address
    return AddressOut(
        id=address.id,
        recipient_name=address.recipient_name,
        recipient_mobile=address.recipient_mobile_e164,
        line1=address.line1,
        landmark=address.landmark,
        area=ServiceAreaOut.model_validate(placed.area),
        is_default=address.is_default,
    )


@router.get("")
async def get_me(session: SessionDep, actor: ActorDep) -> MeOut:
    contact = await auth.get_contact(session, actor.user_id)
    return MeOut(
        id=actor.user_id,
        mobile=contact.mobile,
        language=contact.language,
        substitution_default=await service.substitution_default(session, actor.user_id),
    )


@router.patch("", status_code=204, dependencies=[ACTIVE_ACCOUNT])
async def update_me(session: SessionDep, actor: ActorDep, body: MeUpdate) -> None:
    if body.language:
        await auth.set_language(session, actor.user_id, body.language)
    if body.substitution_default:
        await service.set_substitution_default(session, actor.user_id, body.substitution_default)
    await session.commit()


@router.get("/addresses")
async def list_addresses(session: SessionDep, actor: ActorDep) -> list[AddressOut]:
    return [_address_out(a) for a in await service.list_addresses(session, actor.user_id)]


@router.post("/addresses", status_code=201, dependencies=[ACTIVE_ACCOUNT])
async def add_address(session: SessionDep, actor: ActorDep, body: AddressIn) -> AddressOut:
    placed = await service.add_address(session, actor.user_id, body)
    await session.commit()
    return _address_out(placed)


@router.put("/addresses/{address_id}", dependencies=[ACTIVE_ACCOUNT])
async def replace_address(
    session: SessionDep, actor: ActorDep, address_id: UUID, body: AddressIn
) -> AddressOut:
    placed = await service.replace_address(session, actor.user_id, address_id, body)
    await session.commit()
    return _address_out(placed)


@router.post("/addresses/{address_id}/default", dependencies=[ACTIVE_ACCOUNT])
async def choose_address(session: SessionDep, actor: ActorDep, address_id: UUID) -> AddressOut:
    """Deliver here from now on."""
    placed = await service.make_default(session, actor.user_id, address_id)
    await session.commit()
    return _address_out(placed)


@router.delete("/addresses/{address_id}", status_code=204, dependencies=[ACTIVE_ACCOUNT])
async def delete_address(session: SessionDep, actor: ActorDep, address_id: UUID) -> None:
    await service.delete_address(session, actor.user_id, address_id)
    await session.commit()


@router.post("/delete-account", status_code=204)
async def delete_account(session: SessionDep, actor: ActorDep, body: DeleteAccountIn) -> None:
    """Forgets who the customer is. Orders and payments stay, without a name or a number."""
    mobile = await auth.delete_account(
        session, actor=actor, password=body.password.get_secret_value()
    )
    # Asked while the account is held, so no new order can slip in. Refusing undoes the above.
    if await orders.has_unfinished(session, actor.user_id):
        raise OrdersUnfinished
    if await complaints.has_open(session, actor.user_id):
        raise ComplaintOpen
    await service.forget_addresses(session, actor.user_id)
    await orders.forget_customer(session, actor.user_id)
    await complaints.forget_customer(session, actor.user_id)
    await cart.clear_cart(session, actor.user_id)
    await standing_orders.stop(session, actor.user_id)
    await zones.forget_number(session, mobile)
    await idempotency.forget_user(session, actor.user_id)
    await session.commit()
