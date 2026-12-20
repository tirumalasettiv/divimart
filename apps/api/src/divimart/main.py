from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from divimart.core import health
from divimart.core.access_log import AccessLogMiddleware
from divimart.core.config import Settings, get_settings
from divimart.core.db import create_engine, create_session_factory
from divimart.core.errors import ProblemOut, install_error_handlers
from divimart.core.logging import configure_logging
from divimart.core.security import AccessTokens
from divimart.integrations.razorpay import create_payment_gateway
from divimart.integrations.sms import create_sms_sender
from divimart.integrations.storage import create_storage
from divimart.modules.admin.router import router as admin_router
from divimart.modules.auth.router import router as auth_router
from divimart.modules.cart.router import router as cart_router
from divimart.modules.catalog.router import router as catalog_router
from divimart.modules.complaints.router import router as complaints_router
from divimart.modules.customers.router import router as customers_router
from divimart.modules.delivery.router import router as rider_router
from divimart.modules.media.router import router as media_router
from divimart.modules.orders.router import router as orders_router
from divimart.modules.payments.router import router as payments_router
from divimart.modules.payments.router import simulator_router
from divimart.modules.slots.router import router as slots_router
from divimart.modules.standing_orders.router import router as standing_orders_router
from divimart.modules.zones.router import router as zones_router

API_PREFIX = "/api/v1"


def _operation_id(route: APIRoute) -> str:
    return route.name


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(
        title="DiviMart API",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
    )
    app.state.settings = settings
    app.state.sessions = create_session_factory(engine)
    app.state.access_tokens = AccessTokens(settings)
    app.state.sms = create_sms_sender(settings)
    app.state.storage = create_storage(settings)
    app.state.payment_gateway = create_payment_gateway(settings)
    app.add_middleware(AccessLogMiddleware, trusted_proxy_hops=settings.trusted_proxy_hops)
    install_error_handlers(app)

    api = APIRouter(
        prefix=API_PREFIX,
        responses={"default": {"model": ProblemOut, "description": "Any error"}},
    )
    for router in (
        health.router,
        auth_router,
        customers_router,
        zones_router,
        catalog_router,
        slots_router,
        cart_router,
        orders_router,
        standing_orders_router,
        payments_router,
        complaints_router,
        media_router,
        rider_router,
        admin_router,
    ):
        api.include_router(router)
    if settings.payment_provider == "simulated":
        api.include_router(simulator_router)
    app.include_router(api)
    return app
