from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, func, or_, select, true, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.errors import ApiError, NotFound
from divimart.core.types import Page
from divimart.modules.catalog.domain import price_per_measure
from divimart.modules.catalog.models import (
    Category,
    Product,
    ProductVariant,
    SearchAlias,
    StockMovement,
)
from divimart.modules.catalog.schemas import ProductOut, VariantOut


class OutOfStock(ApiError):
    status, code = 409, "out_of_stock"
    title_en = "{item} just sold out or has fewer left. Please change your cart."
    title_te = "{item} అయిపోయింది లేదా తక్కువగా ఉంది. మీ కార్ట్ మార్చండి."


@dataclass(frozen=True)
class SaleItem:
    """One pack as it can be bought right now."""

    variant_id: UUID
    name_en: str
    name_te: str
    pack_label_en: str
    pack_label_te: str
    price_paise: int
    mrp_paise: int
    cod_eligible: bool
    available_qty: int


# 1 is the same word. Lower lets in more mistakes, and more products nobody asked for.
_CLOSE_ENOUGH = 0.55

# The one place that decides whether an item may be paid for on delivery.
_cod_eligible = func.coalesce(Product.cod_eligible_override, Category.cod_eligible)

_in_stock = ProductVariant.stock_qty > ProductVariant.reserved_qty


async def list_categories(session: AsyncSession) -> Sequence[Category]:
    return (await session.scalars(select(Category).order_by(Category.sort_order))).all()


async def categories_of(session: AsyncSession, variant_ids: Iterable[UUID]) -> dict[UUID, Category]:
    """The shelf each pack stands on, also for packs no longer sold."""
    rows = await session.execute(
        select(ProductVariant.id, Category)
        .join(Product, Product.id == ProductVariant.product_id)
        .join(Category, Category.id == Product.category_id)
        .where(ProductVariant.id.in_(list(variant_ids)))
    )
    return {variant_id: category for variant_id, category in rows}


async def list_products(
    session: AsyncSession,
    *,
    category: str | None = None,
    q: str | None = None,
    slug: str | None = None,
    cursor: str | None = None,
    limit: int,
) -> Page[ProductOut]:
    # A saved link to one product still opens when it is sold out. Lists leave it out.
    shown = and_(ProductVariant.active, true() if slug else _in_stock)
    has_packs = select(ProductVariant.id).where(ProductVariant.product_id == Product.id, shown)
    query: Select[Product, Category, bool] = (
        select(Product, Category, _cod_eligible)
        .join(Category, Category.id == Product.category_id)
        .where(Product.active, has_packs.exists())
        .order_by(Category.sort_order, Product.sort_order, Product.id)
        .limit(limit + 1)
    )
    if category:
        query = query.where(Category.slug == category)
    if slug:
        query = query.where(Product.slug == slug)
    if q:
        query = query.where(_matches(q))
    if cursor:
        after = select(Category.sort_order, Product.sort_order, Product.id).join(
            Category, Category.id == Product.category_id
        )
        place = (await session.execute(after.where(Product.slug == cursor))).one_or_none()
        if place:
            query = query.where(
                tuple_(Category.sort_order, Product.sort_order, Product.id) > tuple_(*place)
            )
    rows = (await session.execute(query)).all()
    page = rows[:limit]
    packs = await _variants(session, [product.id for product, _, _ in page], shown)
    return Page(
        items=[
            ProductOut(
                slug=product.slug,
                category_slug=shelf.slug,
                name_en=product.name_en,
                name_te=product.name_te,
                cod_eligible=cod_eligible,
                image_id=product.image_id,
                variants=packs[product.id],
            )
            for product, shelf, cod_eligible in page
        ],
        next_cursor=page[-1][0].slug if len(rows) > limit else None,
    )


async def get_product(session: AsyncSession, slug: str) -> ProductOut:
    found = await list_products(session, slug=slug, limit=1)
    if not found.items:
        raise NotFound
    return found.items[0]


def _matches(q: str) -> ColumnElement[bool]:
    """Any of a product's names in either language, or a word people use for it. Forgives a typo."""
    wanted = q.strip().lower()
    alias = select(SearchAlias.id).where(
        SearchAlias.product_id == Product.id,
        SearchAlias.alias.contains(wanted, autoescape=True)
        | (func.word_similarity(wanted, SearchAlias.alias) >= _CLOSE_ENOUGH),
    )
    return or_(
        Product.name_en.icontains(wanted, autoescape=True),
        Product.name_te.contains(wanted, autoescape=True),
        func.word_similarity(wanted, func.lower(Product.name_en)) >= _CLOSE_ENOUGH,
        alias.exists(),
    )


async def _variants(
    session: AsyncSession, product_ids: Sequence[UUID], shown: ColumnElement[bool]
) -> Mapping[UUID, list[VariantOut]]:
    variants = await session.scalars(
        select(ProductVariant)
        .where(ProductVariant.product_id.in_(product_ids), shown)
        .order_by(ProductVariant.price_paise)
    )
    by_product: defaultdict[UUID, list[VariantOut]] = defaultdict(list)
    for variant in variants:
        per_measure, measure = price_per_measure(
            variant.price_paise, variant.unit, variant.pack_qty
        )
        by_product[variant.product_id].append(
            VariantOut(
                id=variant.id,
                pack_label_en=variant.pack_label_en,
                pack_label_te=variant.pack_label_te,
                note_en=variant.note_en,
                note_te=variant.note_te,
                price_paise=variant.price_paise,
                mrp_paise=variant.mrp_paise,
                price_per_measure_paise=per_measure,
                measure=measure,
                in_stock=variant.stock_qty > variant.reserved_qty,
            )
        )
    return by_product


async def get_sale_items(
    session: AsyncSession, variant_ids: Iterable[UUID]
) -> Mapping[UUID, SaleItem]:
    """Items withdrawn from sale are left out."""
    return await _sale_items(session, _on_sale().where(ProductVariant.id.in_(list(variant_ids))))


async def get_any_items(
    session: AsyncSession, variant_ids: Iterable[UUID]
) -> Mapping[UUID, SaleItem]:
    """Also those withdrawn from sale, to show what they are. Never to sell them."""
    return await _sale_items(session, _packs().where(ProductVariant.id.in_(list(variant_ids))))


async def list_similar(
    session: AsyncSession, variant_id: UUID, *, limit: int = 50
) -> Sequence[SaleItem]:
    """Other packs in stock from the same shelf: the same product first, then the nearest price."""
    wanted = (
        await session.execute(
            select(ProductVariant.product_id, ProductVariant.price_paise, Product.category_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(ProductVariant.id == variant_id)
        )
    ).one()
    query = (
        _on_sale()
        .where(
            Product.category_id == wanted.category_id,
            ProductVariant.id != variant_id,
            _in_stock,
        )
        .order_by(
            ProductVariant.product_id != wanted.product_id,
            func.abs(ProductVariant.price_paise - wanted.price_paise),
            ProductVariant.id,
        )
        .limit(limit)
    )
    return list((await _sale_items(session, query)).values())


def _on_sale() -> Select[ProductVariant, Product, bool]:
    return _packs().where(ProductVariant.active, Product.active)


def _packs() -> Select[ProductVariant, Product, bool]:
    return (
        select(ProductVariant, Product, _cod_eligible)
        .join(Product, Product.id == ProductVariant.product_id)
        .join(Category, Category.id == Product.category_id)
        # Prices must be today's, even if this session read them a moment ago.
        .execution_options(populate_existing=True)
    )


async def _sale_items(
    session: AsyncSession, query: Select[ProductVariant, Product, bool]
) -> Mapping[UUID, SaleItem]:
    rows = await session.execute(query)
    return {
        variant.id: SaleItem(
            variant_id=variant.id,
            name_en=product.name_en,
            name_te=product.name_te,
            pack_label_en=variant.pack_label_en,
            pack_label_te=variant.pack_label_te,
            price_paise=variant.price_paise,
            mrp_paise=variant.mrp_paise,
            cod_eligible=cod_eligible,
            available_qty=variant.stock_qty - variant.reserved_qty,
        )
        for variant, product, cod_eligible in rows
    }


async def reserve_stock(
    session: AsyncSession, order_id: UUID, lines: Iterable[tuple[SaleItem, int]]
) -> None:
    """All or nothing: raises `OutOfStock` for the first line that cannot be covered."""
    # Always in the same order, so two orders for the same items cannot block each other.
    for item, qty in sorted(lines, key=lambda line: line[0].variant_id):
        if not await _reserve(session, order_id, item.variant_id, qty):
            raise OutOfStock(
                item={
                    "en": f"{item.name_en} ({item.pack_label_en})",
                    "te": f"{item.name_te} ({item.pack_label_te})",
                }
            )


async def reserve_packs(
    session: AsyncSession, order_id: UUID, lines: Iterable[tuple[UUID, int]]
) -> None:
    """The same, for packs known only by their id."""
    quantities = list(lines)
    items = await get_sale_items(session, [variant_id for variant_id, _ in quantities])
    await reserve_stock(session, order_id, [(items[pack], qty) for pack, qty in quantities])


async def reserve_again(
    session: AsyncSession, order_id: UUID, lines: Iterable[tuple[UUID, int]]
) -> bool:
    """For an order whose stock was given back. False, with nothing reserved, if it is gone."""
    async with session.begin_nested() as attempt:
        for variant_id, qty in sorted(lines):
            if not await _reserve(session, order_id, variant_id, qty):
                await attempt.rollback()
                return False
    return True


async def _reserve(session: AsyncSession, order_id: UUID, variant_id: UUID, qty: int) -> bool:
    reserved = await session.scalar(
        update(ProductVariant)
        .where(
            ProductVariant.id == variant_id,
            ProductVariant.stock_qty - ProductVariant.reserved_qty >= qty,
        )
        .values(reserved_qty=ProductVariant.reserved_qty + qty)
        .returning(ProductVariant.id)
    )
    if reserved is None:
        return False
    session.add(StockMovement(variant_id=variant_id, kind="reserve", qty=qty, order_id=order_id))
    return True


async def release_stock(
    session: AsyncSession, order_id: UUID, lines: Iterable[tuple[UUID, int]]
) -> None:
    for variant_id, qty in sorted(lines):
        await session.execute(
            update(ProductVariant)
            .where(ProductVariant.id == variant_id)
            .values(reserved_qty=ProductVariant.reserved_qty - qty)
        )
        session.add(
            StockMovement(variant_id=variant_id, kind="release", qty=qty, order_id=order_id)
        )


async def hold_stock(session: AsyncSession, variant_ids: Iterable[UUID]) -> None:
    await session.execute(
        select(ProductVariant.id)
        .where(ProductVariant.id.in_(list(variant_ids)))
        .order_by(ProductVariant.id)
        .with_for_update()
    )


async def pack_stock(
    session: AsyncSession, order_id: UUID, lines: Iterable[tuple[UUID, int, int]]
) -> None:
    """Takes packed goods off the shelf: (pack, ordered, packed). What was short was not there, so
    it leaves the count too.
    """
    for variant_id, ordered, packed in sorted(lines):
        await session.execute(
            update(ProductVariant)
            .where(ProductVariant.id == variant_id)
            .values(
                stock_qty=ProductVariant.stock_qty - ordered,
                reserved_qty=ProductVariant.reserved_qty - ordered,
            )
        )
        for kind, qty in (("pack", packed), ("adjust", ordered - packed)):
            if qty:
                session.add(
                    StockMovement(variant_id=variant_id, kind=kind, qty=qty, order_id=order_id)
                )
