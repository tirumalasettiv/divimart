from fastapi import APIRouter

from divimart.core.deps import ADMIN, SessionDep
from divimart.modules.admin.schemas import SlotSummaryOut
from divimart.modules.orders import service as orders
from divimart.modules.payments import service as payments
from divimart.modules.slots import service as slots

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/slots/current/summary")
async def summarise_current_slot(session: SessionDep) -> SlotSummaryOut:
    slot = await slots.current_slot(session)
    totals = await orders.slot_totals(session, slot.id)
    return SlotSummaryOut(
        slot_id=slot.id,
        cutoff_at=slot.cutoff_at,
        delivery_date=slot.delivery_date,
        order_count=totals.order_count,
        paid_online_paise=totals.paid_online_paise,
        cod_due_paise=totals.cod_due_paise,
        failed_refund_order_ids=list(await payments.failed_refund_orders(session)),
    )
