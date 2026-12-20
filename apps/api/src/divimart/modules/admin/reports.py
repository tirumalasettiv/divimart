import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from io import StringIO
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.audit import AuditLog
from divimart.core.db_types import OrderStatus
from divimart.core.deps import ADMIN, SessionDep
from divimart.core.time import INDIA
from divimart.core.types import Page
from divimart.modules.admin.schemas import (
    AuditEntryOut,
    CategorySalesOut,
    VillageSalesOut,
    WeeklyReportOut,
)
from divimart.modules.auth import service as auth
from divimart.modules.catalog import service as catalog
from divimart.modules.complaints import service as complaints
from divimart.modules.delivery import service as delivery
from divimart.modules.orders import service as orders
from divimart.modules.payments import service as payments
from divimart.modules.slots import service as slots

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/reports/weekly")
async def get_weekly_report(session: SessionDep, slot_id: UUID) -> WeeklyReportOut:
    return await _weekly(session, slot_id)


@router.get("/reports/weekly.csv", response_class=Response)
async def download_weekly_report(session: SessionDep, slot_id: UUID) -> Response:
    """The same numbers as the page, in rupees, for a spreadsheet."""
    report = await _weekly(session, slot_id)
    text = StringIO()
    out = csv.writer(text)
    out.writerow(["section", "name", "orders", "amount_rupees"])
    for village in report.villages:
        out.writerow(
            ["village", _plain(village.village_en), village.order_count, _rs(village.sales_paise)]
        )
        out.writerow(["cod_failures", _plain(village.village_en), village.cod_failure_count, ""])
    for category in report.categories:
        out.writerow(["category", _plain(category.name_en), "", _rs(category.sales_paise)])
    out.writerow(["total", "goods delivered", report.delivered_count, _rs(report.goods_paise)])
    out.writerow(["total", "delivery fees", "", _rs(report.fees_paise)])
    out.writerow(["total", "kept online", "", _rs(report.online_paise)])
    out.writerow(["total", "collected at the door", "", _rs(report.cod_paise)])
    out.writerow(["total", "refunded", "", _rs(report.refunded_paise)])
    out.writerow(["total", "short items", report.short_item_count, ""])
    out.writerow(["total", "complaints", report.complaint_count, ""])
    # The mark makes Excel read the file as UTF-8.
    return Response(
        "\ufeff" + text.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="divimart-{report.delivery_date}.csv"'
        },
    )


@router.get("/audit-log")
async def search_audit_log(
    session: SessionDep,
    action: Annotated[str | None, Query(max_length=80)] = None,
    entity_id: UUID | None = None,
    actor_id: UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Page[AuditEntryOut]:
    """Who changed what, the newest first. Days are days in India."""
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit + 1)
    if action:
        query = query.where(AuditLog.action.startswith(action, autoescape=True))
    if entity_id:
        query = query.where(AuditLog.entity_id == entity_id)
    if actor_id:
        query = query.where(AuditLog.actor_id == actor_id)
    if from_date:
        query = query.where(AuditLog.created_at >= _midnight(from_date))
    if to_date:
        query = query.where(AuditLog.created_at < _midnight(to_date + timedelta(days=1)))
    if cursor:
        query = query.where(AuditLog.id < cursor)
    rows = (await session.scalars(query)).all()
    names = await auth.staff_names(session, {row.actor_id for row in rows})
    return Page(
        items=[
            AuditEntryOut(
                id=row.id,
                happened_at=row.created_at,
                action=row.action,
                entity=row.entity,
                entity_id=row.entity_id,
                actor_id=row.actor_id,
                actor_role=row.actor_role,
                actor_name=names.get(row.actor_id) if row.actor_id else None,
                before=row.before,
                after=row.after,
            )
            for row in rows[:limit]
        ],
        next_cursor=str(rows[limit - 1].id) if len(rows) > limit else None,
    )


async def _weekly(session: AsyncSession, slot_id: UUID) -> WeeklyReportOut:
    slot = await slots.find_slot(session, slot_id)
    booked = await orders.list_for_slot(session, slot_id)
    shelves = await catalog.categories_of(
        session, {item.variant_id for found in booked for item in found.order.items}
    )
    stops = [
        stop
        for batch in await delivery.list_batches(session, slot_id)
        for stop in await delivery.get_stops(session, batch.id)
    ]
    by_village: defaultdict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"orders": 0, "sales": 0, "failures": 0}
    )
    by_category: defaultdict[UUID, int] = defaultdict(int)
    goods = fees = online = refunded = delivered = short = 0
    failed_cod = await payments.orders_with_failed_cod(
        session, [found.order.id for found in booked]
    )
    for found in booked:
        order = found.order
        address: dict[str, Any] = order.address_snapshot
        village = by_village[address["village_en"], address["village_te"]]
        village["orders"] += 1
        village["failures"] += order.id in failed_cod
        short += sum(
            item.packed_qty is not None and item.packed_qty < item.ordered_qty
            for item in order.items
        )
        online += order.online_payable_paise - found.refunded_paise
        refunded += found.refunded_paise
        if order.status not in (OrderStatus.DELIVERED, OrderStatus.PARTIALLY_DELIVERED):
            continue
        delivered += 1
        fees += order.delivery_fee_paise
        for item in order.items:
            amount = item.unit_price_paise * item.final_qty
            goods += amount
            village["sales"] += amount
            by_category[shelves[item.variant_id].id] += amount
    categories = {category.id: category for category in shelves.values()}
    return WeeklyReportOut(
        slot_id=slot.id,
        delivery_date=slot.delivery_date,
        order_count=len(booked),
        delivered_count=delivered,
        goods_paise=goods,
        fees_paise=fees,
        online_paise=online,
        cod_paise=sum(stop.cod_collected_paise for stop in stops),
        refunded_paise=refunded,
        short_item_count=short,
        complaint_count=await complaints.count_for_slot(session, slot_id),
        villages=[
            VillageSalesOut(
                village_en=names[0],
                village_te=names[1],
                order_count=numbers["orders"],
                sales_paise=numbers["sales"],
                cod_failure_count=numbers["failures"],
            )
            for names, numbers in sorted(by_village.items())
        ],
        categories=[
            CategorySalesOut(
                name_en=categories[key].name_en,
                name_te=categories[key].name_te,
                sales_paise=amount,
            )
            for key, amount in sorted(
                by_category.items(), key=lambda pair: categories[pair[0]].sort_order
            )
        ],
    )


def _rs(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


def _plain(text: str) -> str:
    """Keeps a spreadsheet from running a name as a formula."""
    return f"'{text}" if text[:1] in "=+-@\t\r" else text


def _midnight(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=INDIA)
