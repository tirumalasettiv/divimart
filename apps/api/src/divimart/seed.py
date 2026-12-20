"""Sample products for a laptop, run by `make dev` after the migrations. Safe to run again.

The names, packs and prices come from the design previews. They are samples, so this refuses to run
anywhere but dev: the real catalog is the owner's (O7).
"""

import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.config import get_settings
from divimart.core.db import create_engine, create_session_factory
from divimart.core.time import utc_now
from divimart.modules.catalog.models import (
    Category,
    Product,
    ProductVariant,
    SearchAlias,
    StockMovement,
)
from divimart.modules.media import models as _media  # noqa: F401 - products refer to its table
from divimart.modules.slots import service as slots

_STOCK = 50

# slug, category, English, Telugu, then packs: label, Telugu label, note, unit, quantity, paise
_PRODUCTS = [
    (
        "sona-masoori-rice",
        "rice",
        "Sona Masoori Rice",
        "సోనా మసూరి బియ్యం",
        [
            ("5 kg bag", "5 కేజీల బ్యాగ్", "Raw, aged 1 year", "kg", 5, 34000),
            ("25 kg bag", "25 కేజీల బ్యాగ్", "Family pack", "kg", 25, 152500),
        ],
    ),
    (
        "bpt-5204-rice",
        "rice",
        "BPT 5204 Rice",
        "బీపీటీ బియ్యం",
        [("10 kg bag", "10 కేజీల బ్యాగ్", "Bapatla, fine grain", "kg", 10, 62000)],
    ),
    (
        "toor-dal",
        "pulses",
        "Toor Dal",
        "కందిపప్పు",
        [("1 kg", "1 కేజీ", "Unpolished", "kg", 1, 16000)],
    ),
    (
        "moong-dal",
        "pulses",
        "Moong Dal",
        "పెసరపప్పు",
        [("1 kg", "1 కేజీ", "Split, yellow", "kg", 1, 13000)],
    ),
    (
        "urad-dal",
        "pulses",
        "Urad Dal",
        "మినపప్పు",
        [("1 kg", "1 కేజీ", "For idli and dosa", "kg", 1, 14000)],
    ),
    (
        "tomato",
        "vegetables",
        "Tomato",
        "టమాటా",
        [("1 kg", "1 కేజీ", "Country, firm", "kg", 1, 3000)],
    ),
    (
        "onion",
        "vegetables",
        "Onion",
        "ఉల్లిపాయలు",
        [("1 kg", "1 కేజీ", "Medium size", "kg", 1, 4000)],
    ),
    (
        "brinjal",
        "vegetables",
        "Brinjal",
        "వంకాయ",
        [("500 g", "500 గ్రా", "Purple, small", "g", 500, 2500)],
    ),
    (
        "green-chilli",
        "vegetables",
        "Green Chilli",
        "పచ్చిమిర్చి",
        [("250 g", "250 గ్రా", "Medium hot", "g", 250, 1500)],
    ),
    (
        "ladies-finger",
        "vegetables",
        "Ladies Finger",
        "బెండకాయ",
        [("500 g", "500 గ్రా", "Tender", "g", 500, 3000)],
    ),
]


# What people in the delivery area call them, in English letters and Telugu.
_ALIASES = {
    "sona-masoori-rice": ["biyyam", "sannabiyyam", "rice"],
    "bpt-5204-rice": ["biyyam", "bpt", "samba masuri", "rice"],
    "toor-dal": ["kandi pappu", "kandipappu", "arhar dal"],
    "moong-dal": ["pesara pappu", "pesarapappu"],
    "urad-dal": ["minapa pappu", "minapappu"],
    "tomato": ["tamata"],
    "onion": ["ullipaya", "ulli"],
    "potato": ["bangaladumpa", "aloo"],
    "brinjal": ["vankaya", "eggplant"],
    "green-chilli": ["pachi mirchi", "mirapakaya"],
    "ladies-finger": ["bendakaya", "okra"],
}


async def add_sample_products(session: AsyncSession) -> None:
    categories = {c.slug: c.id for c in await session.scalars(select(Category))}
    present = set(await session.scalars(select(Product.slug)))
    for place, (slug, category, name_en, name_te, packs) in enumerate(_PRODUCTS):
        if slug in present:
            continue
        product = Product(
            category_id=categories[category],
            slug=slug,
            name_en=name_en,
            name_te=name_te,
            sort_order=place,
            active=True,
        )
        session.add(product)
        await session.flush()
        for alias in _ALIASES.get(slug, ()):
            session.add(SearchAlias(product_id=product.id, alias=alias))
        for label_en, label_te, note, unit, quantity, paise in packs:
            variant = ProductVariant(
                product_id=product.id,
                sku=f"{slug}-{quantity}{unit}",
                pack_label_en=label_en,
                pack_label_te=label_te,
                note_en=note,
                unit=unit,
                pack_qty=Decimal(quantity),
                mrp_paise=paise,
                price_paise=paise,
                stock_qty=_STOCK,
            )
            session.add(variant)
            await session.flush()
            session.add(StockMovement(variant_id=variant.id, kind="receive", qty=_STOCK))


async def main() -> None:
    settings = get_settings()
    if settings.app_env != "dev":
        raise SystemExit("sample products are only for APP_ENV=dev")
    engine = create_engine(settings)
    async with create_session_factory(engine)() as session:
        await add_sample_products(session)
        await slots.close_due_slot(session, utc_now())
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
