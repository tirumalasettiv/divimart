from collections.abc import Sequence
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.errors import ApiError, NotFound
from divimart.modules.zones.models import ServiceArea, ServiceWaitlist


class AreaNotServed(ApiError):
    status, code = 404, "area_not_served"
    title_en = "We don't deliver to this pincode yet."
    title_te = "ఈ పిన్‌కోడ్‌కు మేము ఇంకా డెలివరీ చేయడం లేదు."


async def areas_for_pincode(session: AsyncSession, pincode: str) -> Sequence[ServiceArea]:
    areas = await session.scalars(
        select(ServiceArea)
        .where(ServiceArea.pincode == pincode, ServiceArea.active)
        .order_by(ServiceArea.village_en)
    )
    found = areas.all()
    if not found:
        raise AreaNotServed
    return found


async def list_areas(session: AsyncSession) -> Sequence[ServiceArea]:
    """Every village, also those no longer served: old orders still name them."""
    return (
        await session.scalars(
            select(ServiceArea).order_by(ServiceArea.town, ServiceArea.village_en)
        )
    ).all()


async def get_area(session: AsyncSession, area_id: UUID) -> ServiceArea:
    area = await session.get(ServiceArea, area_id)
    if area is None:
        raise NotFound
    return area


async def forget_number(session: AsyncSession, mobile: str) -> None:
    await session.execute(delete(ServiceWaitlist).where(ServiceWaitlist.mobile_e164 == mobile))


async def position_of(
    session: AsyncSession, *, pincode: str, village_en: str
) -> tuple[Decimal, Decimal] | None:
    area = await session.scalar(
        select(ServiceArea).where(
            ServiceArea.pincode == pincode, ServiceArea.village_en == village_en
        )
    )
    if area is None or area.geo_lat is None or area.geo_lng is None:
        return None
    return area.geo_lat, area.geo_lng


async def get_active_area(session: AsyncSession, area_id: UUID) -> ServiceArea:
    area = await session.get(ServiceArea, area_id)
    if area is None or not area.active:
        raise AreaNotServed
    return area


async def join_waitlist(session: AsyncSession, *, mobile: str, pincode: str) -> None:
    await session.execute(
        insert(ServiceWaitlist).values(mobile_e164=mobile, pincode=pincode).on_conflict_do_nothing()
    )
