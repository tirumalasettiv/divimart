"""Every admin route, one file per area of the console."""

from fastapi import APIRouter

from divimart.modules.admin import (
    catalog,
    complaints,
    customers,
    dashboard,
    fulfilment,
    orders,
    reports,
    settings,
)

router = APIRouter()
for area in (dashboard, orders, customers, fulfilment, catalog, complaints, reports, settings):
    router.include_router(area.router)
router.include_router(settings.public_router)
