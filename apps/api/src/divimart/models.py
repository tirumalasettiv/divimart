"""Imports every table, so Alembic sees them all. Only Alembic should import this."""

from divimart.core import app_settings, audit, idempotency
from divimart.core.db import Base
from divimart.modules.auth import models as auth
from divimart.modules.cart import models as cart
from divimart.modules.catalog import models as catalog
from divimart.modules.complaints import models as complaints
from divimart.modules.customers import models as customers
from divimart.modules.delivery import models as delivery
from divimart.modules.media import models as media
from divimart.modules.notifications import models as notifications
from divimart.modules.orders import models as orders
from divimart.modules.payments import models as payments
from divimart.modules.slots import models as slots
from divimart.modules.standing_orders import models as standing_orders
from divimart.modules.zones import models as zones

__all__ = [
    "app_settings",
    "audit",
    "auth",
    "cart",
    "catalog",
    "complaints",
    "customers",
    "delivery",
    "idempotency",
    "media",
    "notifications",
    "orders",
    "payments",
    "slots",
    "standing_orders",
    "zones",
]

metadata = Base.metadata
