from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from divimart.core import audit
from divimart.core.errors import ApiError, InvalidTransition, NotFound
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.core.types import SubstitutionPref
from divimart.modules.customers.models import Address, CodFlagEvent, CustomerProfile
from divimart.modules.customers.schemas import AddressIn
from divimart.modules.zones import service as zones
from divimart.modules.zones.models import ServiceArea


class OrdersUnfinished(ApiError):
    status, code = 409, "orders_unfinished"
    title_en = "You still have an order on its way. You can delete your account after it arrives."
    title_te = "మీ ఆర్డర్ ఒకటి ఇంకా రావాల్సి ఉంది. అది అందిన తర్వాత ఖాతాను తొలగించవచ్చు."


class ComplaintOpen(ApiError):
    status, code = 409, "complaint_open"
    title_en = "We are still answering what you reported. You can delete your account after that."
    title_te = "మీరు చెప్పిన సమస్యకు ఇంకా సమాధానం ఇస్తున్నాము. తర్వాత ఖాతాను తొలగించవచ్చు."


@dataclass(frozen=True)
class PlacedAddress:
    address: Address
    area: ServiceArea


@dataclass(frozen=True)
class FoundCustomer:
    profile: CustomerProfile
    address: PlacedAddress | None
    """The default address, whose recipient is the only name we hold for a customer."""


def create_profile(session: AsyncSession, *, user_id: UUID, consent_version: str) -> None:
    session.add(
        CustomerProfile(user_id=user_id, consent_version=consent_version, consented_at=utc_now())
    )


async def may_pay_on_delivery(session: AsyncSession, user_id: UUID) -> bool:
    flagged = await session.scalar(
        select(CustomerProfile.cod_defaulter).where(CustomerProfile.user_id == user_id)
    )
    return flagged is False


async def flagged_among(session: AsyncSession, user_ids: Collection[UUID]) -> set[UUID]:
    """Which of these customers an admin has marked as COD defaulters."""
    return set(
        await session.scalars(
            select(CustomerProfile.user_id).where(
                CustomerProfile.user_id.in_(user_ids), CustomerProfile.cod_defaulter
            )
        )
    )


async def get_profile(session: AsyncSession, user_id: UUID) -> CustomerProfile:
    profile = await session.get(CustomerProfile, user_id)
    if profile is None:
        raise NotFound
    return profile


async def substitution_default(session: AsyncSession, user_id: UUID) -> SubstitutionPref:
    return cast(SubstitutionPref, (await get_profile(session, user_id)).substitution_default)


async def set_substitution_default(
    session: AsyncSession, user_id: UUID, pref: SubstitutionPref
) -> None:
    (await get_profile(session, user_id)).substitution_default = pref


async def set_cod_flag(
    session: AsyncSession, *, actor: Actor, user_id: UUID, is_flagged: bool, reason: str
) -> None:
    """The only code that changes the flag: an admin decides, never a rule."""
    profile = await session.get(CustomerProfile, user_id, with_for_update=True)
    if profile is None:
        raise NotFound
    if profile.cod_defaulter is is_flagged:
        raise InvalidTransition
    profile.cod_defaulter = is_flagged
    session.add(
        CodFlagEvent(user_id=user_id, is_flagged=is_flagged, reason=reason, actor_id=actor.user_id)
    )
    audit.record(
        session,
        actor=actor,
        action=f"customer.cod_defaulter_{'flagged' if is_flagged else 'cleared'}",
        entity="customer",
        entity_id=user_id,
        before={"cod_defaulter": not is_flagged},
        after={"cod_defaulter": is_flagged, "reason": reason},
    )


async def list_flag_events(session: AsyncSession, user_id: UUID) -> Sequence[CodFlagEvent]:
    """The newest first."""
    return (
        await session.scalars(
            select(CodFlagEvent)
            .where(CodFlagEvent.user_id == user_id)
            .order_by(CodFlagEvent.id.desc())
        )
    ).all()


async def search_customers(
    session: AsyncSession,
    *,
    name: str | None,
    user_ids: Collection[UUID] | None,
    cursor: UUID | None,
    limit: int,
) -> tuple[Sequence[FoundCustomer], UUID | None]:
    """The newest customers first. `name` is looked for among the recipients of their addresses."""
    current = Address.deleted_at.is_(None) & (Address.user_id == CustomerProfile.user_id)
    query = (
        select(CustomerProfile, Address)
        .outerjoin(Address, current & Address.is_default)
        .order_by(CustomerProfile.user_id.desc())
        .limit(limit + 1)
    )
    if user_ids is not None:
        query = query.where(CustomerProfile.user_id.in_(user_ids))
    if name:
        named = aliased(Address)
        query = query.where(
            select(named.id)
            .where(
                named.user_id == CustomerProfile.user_id,
                named.deleted_at.is_(None),
                named.recipient_name.icontains(name, autoescape=True),
            )
            .exists()
        )
    if cursor:
        query = query.where(CustomerProfile.user_id < cursor)
    rows = (await session.execute(query)).all()
    page = [
        FoundCustomer(profile, await _placed(session, address) if address else None)
        for profile, address in rows[:limit]
    ]
    return page, page[-1].profile.user_id if len(rows) > limit else None


async def list_addresses(session: AsyncSession, user_id: UUID) -> Sequence[PlacedAddress]:
    addresses = await session.scalars(
        select(Address)
        .where(Address.user_id == user_id, Address.deleted_at.is_(None))
        .order_by(Address.is_default.desc(), Address.id.desc())
    )
    return [await _placed(session, address) for address in addresses]


async def get_address(session: AsyncSession, user_id: UUID, address_id: UUID) -> PlacedAddress:
    """Also refuses an address whose village is no longer served."""
    address = await session.scalar(
        select(Address).where(
            Address.id == address_id, Address.user_id == user_id, Address.deleted_at.is_(None)
        )
    )
    if address is None:
        raise NotFound
    return PlacedAddress(address, await zones.get_active_area(session, address.service_area_id))


async def add_address(session: AsyncSession, user_id: UUID, body: AddressIn) -> PlacedAddress:
    """The newest address becomes the default one."""
    area = await zones.get_active_area(session, body.service_area_id)
    await _clear_default(session, user_id)
    address = Address(
        user_id=user_id,
        service_area_id=area.id,
        recipient_name=body.recipient_name,
        recipient_mobile_e164=body.recipient_mobile,
        line1=body.line1,
        landmark=body.landmark or None,
        is_default=True,
        deleted_at=None,
    )
    session.add(address)
    await session.flush()
    return PlacedAddress(address, area)


async def replace_address(
    session: AsyncSession, user_id: UUID, address_id: UUID, body: AddressIn
) -> PlacedAddress:
    current = (await get_address(session, user_id, address_id)).address
    area = await zones.get_active_area(session, body.service_area_id)
    current.service_area_id = area.id
    current.recipient_name = body.recipient_name
    current.recipient_mobile_e164 = body.recipient_mobile
    current.line1 = body.line1
    current.landmark = body.landmark or None
    await session.flush()
    return PlacedAddress(current, area)


async def make_default(session: AsyncSession, user_id: UUID, address_id: UUID) -> PlacedAddress:
    placed = await get_address(session, user_id, address_id)
    await _clear_default(session, user_id)
    placed.address.is_default = True
    await session.flush()
    return placed


async def delete_address(session: AsyncSession, user_id: UUID, address_id: UUID) -> None:
    """Orders keep their own copy. If it was the default, the newest other one takes over."""
    address = await session.scalar(
        select(Address).where(
            Address.id == address_id, Address.user_id == user_id, Address.deleted_at.is_(None)
        )
    )
    if address is None:
        raise NotFound
    was_default, address.is_default, address.deleted_at = address.is_default, False, utc_now()
    await session.flush()
    others = await list_addresses(session, user_id)
    if was_default and others:
        others[0].address.is_default = True


async def forget_addresses(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(
        update(Address)
        .where(Address.user_id == user_id)
        .values(
            recipient_name="-",
            recipient_mobile_e164="",
            line1="-",
            landmark=None,
            is_default=False,
            deleted_at=utc_now(),
        )
    )


async def _clear_default(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(
        update(Address)
        .where(Address.user_id == user_id, Address.is_default)
        .values(is_default=False)
    )


async def _placed(session: AsyncSession, address: Address) -> PlacedAddress:
    # Customers have one or two addresses, and the session remembers areas it has loaded.
    return PlacedAddress(address, await zones.get_area(session, address.service_area_id))
