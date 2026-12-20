from typing import cast
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import idempotency
from divimart.core.db_types import Role
from divimart.core.deps import ActorDep, IdempotencyKey, SessionDep, require_roles
from divimart.core.security import Actor
from divimart.modules.delivery import service
from divimart.modules.delivery.rounds import round_out
from divimart.modules.delivery.schemas import (
    PaperOutcomeIn,
    RiderOutcomeIn,
    RoundOut,
    StopResultOut,
    StopStatus,
)
from divimart.modules.orders import service as orders

router = APIRouter(
    prefix="/rider", tags=["rider"], dependencies=[Depends(require_roles(Role.DELIVERY))]
)


@router.get("/batches/current")
async def get_current_round(session: SessionDep, actor: ActorDep) -> RoundOut | None:
    """The round this rider is out on, or nothing."""
    batch = await service.current_round(session, actor.user_id)
    return await round_out(session, batch) if batch else None


@router.get("/batches/{batch_id}")
async def get_own_round(session: SessionDep, actor: ActorDep, batch_id: UUID) -> RoundOut:
    batch = await service.get_batch(session, batch_id)
    service.check_rider(batch, actor)
    return await round_out(session, batch)


@router.post("/stops/{stop_id}/outcome")
async def record_outcome(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, stop_id: UUID, body: RiderOutcomeIn
) -> StopResultOut:
    """Sent at the door, or later from the phone's queue with the time it was recorded."""
    return await save_outcome(session, actor, key, stop_id, body)


async def save_outcome(
    session: AsyncSession,
    actor: Actor,
    key: UUID,
    stop_id: UUID,
    outcome: RiderOutcomeIn | PaperOutcomeIn,
) -> StopResultOut:
    async def work() -> StopResultOut:
        stop = await service.record_outcome(session, actor=actor, stop_id=stop_id, outcome=outcome)
        booked = await orders.get_booked(session, stop.order_id)
        return StopResultOut(
            id=stop.id,
            status=cast(StopStatus, stop.status),
            order_status=booked.order.status,
        )

    try:
        result = await idempotency.run_once(
            session,
            user_id=actor.user_id,
            key=key,
            operation=f"record_outcome:{stop_id}",
            request=outcome,
            response_model=StopResultOut,
            work=work,
        )
    except service.AlreadyRecorded:
        await service.mark_conflict(session, stop_id)
        raise
    await session.commit()
    return result
