from uuid import UUID

from fastapi import APIRouter

from divimart.core import idempotency
from divimart.core.deps import CUSTOMER, ActorDep, IdempotencyKey, SessionDep
from divimart.modules.auth.deps import ACTIVE_ACCOUNT
from divimart.modules.complaints import service
from divimart.modules.complaints.schemas import ComplaintIn, ComplaintOut

router = APIRouter(tags=["complaints"], dependencies=[CUSTOMER])


@router.post("/complaints", status_code=201, dependencies=[ACTIVE_ACCOUNT])
async def report_problem(
    session: SessionDep, actor: ActorDep, key: IdempotencyKey, body: ComplaintIn
) -> ComplaintOut:
    async def work() -> ComplaintOut:
        return (await service.report(session, actor=actor, body=body)).out()

    reported = await idempotency.run_once(
        session,
        user_id=actor.user_id,
        key=key,
        operation="report_problem",
        request=body,
        response_model=ComplaintOut,
        work=work,
    )
    await session.commit()
    return reported


@router.get("/orders/{order_id}/complaints")
async def list_order_complaints(
    session: SessionDep, actor: ActorDep, order_id: UUID
) -> list[ComplaintOut]:
    """Never more than one per item of the order."""
    return [found.out() for found in await service.list_own(session, actor.user_id, order_id)]
