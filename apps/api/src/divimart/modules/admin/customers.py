from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from divimart.core import audit, idempotency
from divimart.core.deps import ADMIN, ActorDep, IdempotencyKey, SessionDep
from divimart.core.logging import mask_mobile
from divimart.core.types import Page
from divimart.modules.admin.orders import row_out
from divimart.modules.admin.schemas import (
    CodFlagEventOut,
    CustomerAddressOut,
    CustomerName,
    CustomerOut,
    CustomerRowOut,
    CustomerUpdate,
    LastFourDigits,
    PhoneOrderIn,
    PhoneQuoteIn,
    RevealedMobileOut,
)
from divimart.modules.auth import service as auth
from divimart.modules.customers import service
from divimart.modules.orders import service as orders
from divimart.modules.orders.router import order_out, quote_out
from divimart.modules.orders.schemas import OrderOut, QuoteOut
from divimart.modules.zones.schemas import ServiceAreaOut

router = APIRouter(prefix="/admin/customers", tags=["admin"], dependencies=[ADMIN])


@router.get("")
async def search_customers(
    session: SessionDep,
    mobile_last4: LastFourDigits | None = None,
    name: CustomerName | None = None,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[CustomerRowOut]:
    found, next_cursor = await service.search_customers(
        session,
        name=name,
        user_ids=await auth.find_by_last4(session, mobile_last4) if mobile_last4 else None,
        cursor=cursor,
        limit=limit,
    )
    mobiles = await auth.mobiles_of(session, {customer.profile.user_id for customer in found})
    return Page(
        items=[
            CustomerRowOut(
                id=customer.profile.user_id,
                name=customer.address.address.recipient_name if customer.address else None,
                mobile_masked=mask_mobile(mobiles[customer.profile.user_id]),
                village_en=customer.address.area.village_en if customer.address else None,
                village_te=customer.address.area.village_te if customer.address else None,
                is_cod_defaulter=customer.profile.cod_defaulter,
                joined_at=customer.profile.created_at,
            )
            for customer in found
        ],
        next_cursor=str(next_cursor) if next_cursor else None,
    )


@router.get("/{customer_id}")
async def get_customer(session: SessionDep, customer_id: UUID) -> CustomerOut:
    profile = await service.get_profile(session, customer_id)
    contact = await auth.get_contact(session, customer_id)
    return CustomerOut(
        id=customer_id,
        mobile_masked=mask_mobile(contact.mobile),
        language=contact.language,
        joined_at=profile.created_at,
        is_cod_defaulter=profile.cod_defaulter,
        flag_events=[
            CodFlagEventOut(
                is_flagged=event.is_flagged, reason=event.reason, changed_at=event.created_at
            )
            for event in await service.list_flag_events(session, customer_id)
        ],
        cod_failures=[
            row_out(booked, contact.mobile)
            for booked in await orders.list_cod_failures(session, customer_id)
        ],
        addresses=[
            CustomerAddressOut(
                id=placed.address.id,
                recipient_name=placed.address.recipient_name,
                recipient_mobile_masked=mask_mobile(placed.address.recipient_mobile_e164),
                line1=placed.address.line1,
                landmark=placed.address.landmark,
                area=ServiceAreaOut.model_validate(placed.area),
                is_default=placed.address.is_default,
            )
            for placed in await service.list_addresses(session, customer_id)
        ],
    )


@router.patch("/{customer_id}", status_code=204)
async def update_customer(
    session: SessionDep, actor: ActorDep, customer_id: UUID, body: CustomerUpdate
) -> None:
    """Sets or clears the COD defaulter flag."""
    await service.set_cod_flag(
        session,
        actor=actor,
        user_id=customer_id,
        is_flagged=body.is_cod_defaulter,
        reason=body.reason,
    )
    await session.commit()


@router.post("/{customer_id}/reveal-mobile")
async def reveal_customer_mobile(
    session: SessionDep, actor: ActorDep, customer_id: UUID
) -> RevealedMobileOut:
    await service.get_profile(session, customer_id)
    contact = await auth.get_contact(session, customer_id)
    audit.record(
        session,
        actor=actor,
        action="customer.mobile_revealed",
        entity="customer",
        entity_id=customer_id,
    )
    await session.commit()
    return RevealedMobileOut(mobile=contact.mobile)


@router.post("/{customer_id}/quote")
async def quote_phone_order(session: SessionDep, customer_id: UUID, body: PhoneQuoteIn) -> QuoteOut:
    """What an order taken over the phone would cost, and how this customer may pay for it."""
    await service.get_profile(session, customer_id)
    return quote_out(
        await orders.quote_items(session, user_id=customer_id, quantities=_quantities(body))
    )


@router.post("/{customer_id}/orders", status_code=201)
async def place_phone_order(
    session: SessionDep,
    actor: ActorDep,
    key: IdempotencyKey,
    customer_id: UUID,
    body: PhoneOrderIn,
) -> OrderOut:
    """For a customer who called. An online part is paid through the link in the text they get."""
    await service.get_profile(session, customer_id)

    async def work() -> OrderOut:
        placed = await orders.place_by_phone(
            session,
            actor=actor,
            user_id=customer_id,
            address_id=body.address_id,
            quantities=_quantities(body),
            pay_all_online=body.pay_all_online,
        )
        return order_out(placed)

    order = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation=f"place_phone_order:{customer_id}",
        request=body,
        response_model=OrderOut,
        work=work,
    )
    await session.commit()
    return order


def _quantities(body: PhoneQuoteIn) -> dict[UUID, int]:
    return {item.variant_id: item.qty for item in body.items}
