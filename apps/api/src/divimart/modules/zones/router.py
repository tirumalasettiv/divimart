from fastapi import APIRouter

from divimart.core.deps import PUBLIC, SessionDep
from divimart.core.types import Pincode
from divimart.modules.zones import service
from divimart.modules.zones.schemas import ServedOut, ServiceAreaOut, WaitlistIn

router = APIRouter(prefix="/zones", tags=["zones"], dependencies=[PUBLIC])


@router.get("/check")
async def check_pincode(session: SessionDep, pincode: Pincode) -> ServedOut:
    """The villages served in a pincode, or `area_not_served`."""
    areas = await service.areas_for_pincode(session, pincode)
    return ServedOut(areas=[ServiceAreaOut.model_validate(area) for area in areas])


@router.post("/waitlist", status_code=204)
async def join_waitlist(session: SessionDep, body: WaitlistIn) -> None:
    await service.join_waitlist(session, mobile=body.mobile, pincode=body.pincode)
    await session.commit()
