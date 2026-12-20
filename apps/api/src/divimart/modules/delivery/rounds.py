"""Puts a round together for the rider's phone and for the printed sheet."""

from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from divimart.modules.auth import service as auth
from divimart.modules.customers import service as customers
from divimart.modules.delivery import service
from divimart.modules.delivery.models import DeliveryBatch, DeliveryStop
from divimart.modules.delivery.schemas import (
    BatchStatus,
    RoundOut,
    StopItemOut,
    StopOut,
    StopStatus,
)
from divimart.modules.orders import service as orders
from divimart.modules.slots import service as slots


async def round_out(session: AsyncSession, batch: DeliveryBatch) -> RoundOut:
    stops = await service.get_stops(session, batch.id)
    booked = await orders.list_booked(session, [stop.order_id for stop in stops])
    flagged = await customers.flagged_among(session, {b.order.user_id for b in booked.values()})
    names = await auth.staff_names(session, [batch.rider_id])
    slot = await slots.get_slot(session, batch.slot_id)
    shown = [
        _stop_out(stop, booked[stop.order_id], booked[stop.order_id].order.user_id in flagged)
        for stop in stops
    ]
    return RoundOut(
        id=batch.id,
        route_code=batch.route_code,
        status=cast(BatchStatus, batch.status),
        delivery_date=slot.delivery_date,
        rider_name=names.get(batch.rider_id) if batch.rider_id else None,
        cod_due_paise=sum(stop.cod_due_paise for stop in shown),
        stops=shown,
    )


def _stop_out(stop: DeliveryStop, booked: orders.BookedOrder, is_flagged: bool) -> StopOut:
    order = booked.order
    address = order.address_snapshot
    return StopOut(
        id=stop.id,
        sequence=stop.sequence,
        status=cast(StopStatus, stop.status),
        order_id=order.id,
        order_number=order.order_number,
        recipient_name=address["recipient_name"],
        recipient_mobile=address["recipient_mobile_e164"],
        line1=address["line1"],
        landmark=address["landmark"],
        village_en=address["village_en"],
        village_te=address["village_te"],
        pincode=address["pincode"],
        items=[
            StopItemOut(
                id=item.id,
                name_en=item.name_en,
                name_te=item.name_te,
                pack_label_en=item.pack_label_en,
                pack_label_te=item.pack_label_te,
                qty=item.final_qty,
                unit_price_paise=item.unit_price_paise,
                is_prepaid=orders.is_prepaid(order, item),
            )
            for item in order.items
            if item.final_qty or stop.status != "pending"
        ],
        # Until the outcome is known, the order says what is due. Afterwards the stop does.
        cod_due_paise=booked.cod_due_paise if stop.status == "pending" else stop.cod_due_paise,
        cod_collected_paise=stop.cod_collected_paise,
        is_cod_defaulter=is_flagged,
        failure_reason=stop.failure_reason,
        has_conflict=stop.has_conflict,
    )
