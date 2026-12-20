from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from divimart.core import app_settings, audit
from divimart.core.deps import ADMIN, PUBLIC, ActorDep, SessionDep
from divimart.modules.admin.schemas import (
    CloseSlotIn,
    ScheduleIn,
    ScheduleOut,
    SettingsIn,
    SettingsOut,
    ShopStatusOut,
)
from divimart.modules.orders import service as orders
from divimart.modules.slots import service as slots
from divimart.modules.standing_orders import service as standing_orders

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])
public_router = APIRouter(tags=["shop"], dependencies=[PUBLIC])


@public_router.get("/shop/status")
async def get_shop_status(session: SessionDep) -> ShopStatusOut:
    setting = await app_settings.load(session)
    return ShopStatusOut(
        is_online_checkout_on=setting.is_online_checkout_on, is_telugu_on=setting.is_telugu_on
    )


@router.get("/settings")
async def get_shop_settings(session: SessionDep) -> SettingsOut:
    return SettingsOut.model_validate(await app_settings.load(session))


@router.put("/settings")
async def replace_shop_settings(
    session: SessionDep, actor: ActorDep, body: SettingsIn
) -> SettingsOut:
    setting = await app_settings.load(session, for_update=True)
    before, after = _change(setting, SettingsOut.model_validate(setting), body)
    if after:
        audit.record(
            session,
            actor=actor,
            action="settings.changed",
            entity="app_setting",
            entity_id=setting.id,
            before=before,
            after=after,
        )
    await session.commit()
    return SettingsOut.model_validate(body.model_dump())


@router.get("/schedule")
async def get_schedule(session: SessionDep) -> ScheduleOut:
    return ScheduleOut.model_validate(await slots.get_schedule(session))


@router.put("/schedule")
async def replace_schedule(session: SessionDep, actor: ActorDep, body: ScheduleIn) -> ScheduleOut:
    """Applies from the next delivery on: the one open now keeps its times."""
    setting = await slots.get_schedule(session, for_update=True)
    before, after = _change(setting, ScheduleOut.model_validate(setting), body)
    if after:
        audit.record(
            session,
            actor=actor,
            action="schedule.changed",
            entity="schedule_setting",
            entity_id=setting.id,
            before=before,
            after=after,
        )
    await session.commit()
    return ScheduleOut.model_validate(body.model_dump())


@router.post("/slots/{slot_id}/close", status_code=204)
async def close_slot(
    session: SessionDep, actor: ActorDep, slot_id: UUID, body: CloseSlotIn
) -> None:
    """Ends ordering for this delivery now instead of at its cutoff. It cannot be opened again."""
    closed = await slots.close_early(session, slot_id, actor=actor, reason=body.reason)
    await orders.lock_orders(session, closed)
    await standing_orders.give_up_week(session, closed)
    await session.commit()


def _change(
    row: object, current: BaseModel, wanted: BaseModel
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Copies the fields that differ onto `row`. Returns them before and after, for the audit."""
    old, new = current.model_dump(mode="json"), wanted.model_dump(mode="json")
    changed = [name for name in new if new[name] != old[name]]
    for name in changed:
        setattr(row, name, getattr(wanted, name))
    return {name: old[name] for name in changed}, {name: new[name] for name in changed}
