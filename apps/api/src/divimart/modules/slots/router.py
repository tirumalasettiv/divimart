from fastapi import APIRouter

from divimart.core.deps import PUBLIC, SessionDep
from divimart.core.time import utc_now
from divimart.modules.slots import service
from divimart.modules.slots.schemas import SlotOut

router = APIRouter(prefix="/slots", tags=["slots"], dependencies=[PUBLIC])


@router.get("/current")
async def get_current_slot(session: SessionDep) -> SlotOut:
    slot = await service.current_slot(session)
    return SlotOut(
        cutoff_at=slot.cutoff_at,
        delivery_date=slot.delivery_date,
        is_open=slot.cutoff_at > utc_now(),
    )
