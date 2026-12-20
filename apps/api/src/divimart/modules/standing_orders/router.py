from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.deps import CUSTOMER, ActorDep, SessionDep
from divimart.core.errors import NotFound
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.orders.router import quote_out
from divimart.modules.standing_orders import service
from divimart.modules.standing_orders.schemas import (
    OffSaleItemOut,
    SkipIn,
    StandingOrderIn,
    StandingOrderOut,
)

router = APIRouter(prefix="/standing-order", tags=["standing order"], dependencies=[CUSTOMER])


def _standing_out(planned: service.Planned) -> StandingOrderOut:
    return StandingOrderOut(
        quote=quote_out(planned.quote),
        off_sale=[
            OffSaleItemOut(
                variant_id=item.variant_id,
                name_en=item.name_en,
                name_te=item.name_te,
                pack_label_en=item.pack_label_en,
                pack_label_te=item.pack_label_te,
                qty=qty,
            )
            for item, qty in planned.off_sale
        ],
        address_id=planned.standing.address_id,
        pay_all_online=planned.standing.pay_all_online,
        delivery_date=planned.slot.delivery_date,
        places_at=planned.places_at,
        week=planned.week,
    )


async def _current(session: AsyncSession, actor: ActorDep) -> StandingOrderOut:
    planned = await service.find(session, actor.user_id)
    if planned is None:
        raise NotFound
    return _standing_out(planned)


@router.get("")
async def get_standing_order(session: SessionDep, actor: ActorDep) -> StandingOrderOut | None:
    """The basket that is ordered by itself every week, or nothing."""
    planned = await service.find(session, actor.user_id)
    return _standing_out(planned) if planned else None


@router.put("", dependencies=[ACTIVE_ACCOUNT])
async def save_standing_order(
    session: SessionDep, actor: ActorDep, body: StandingOrderIn
) -> StandingOrderOut:
    await service.save(
        session,
        actor.user_id,
        address_id=body.address_id,
        quantities={item.variant_id: item.qty for item in body.items},
        pay_all_online=body.pay_all_online,
    )
    await session.commit()
    return await _current(session, actor)


@router.put("/skip", dependencies=[ACTIVE_ACCOUNT])
async def skip_standing_order(
    session: SessionDep, actor: ActorDep, body: SkipIn
) -> StandingOrderOut:
    """Leaves out this week's order, or takes that back. The weeks after go on as before."""
    await service.skip(session, actor.user_id, is_skipped=body.is_skipped)
    await session.commit()
    return await _current(session, actor)


@router.delete("", status_code=204, dependencies=[ACTIVE_ACCOUNT])
async def stop_standing_order(session: SessionDep, actor: ActorDep) -> None:
    await service.stop(session, actor.user_id)
    await session.commit()
