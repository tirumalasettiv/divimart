"""Changing the catalog. Every change is audited with what it was before."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core import audit
from divimart.core.errors import ApiError, NotFound
from divimart.core.security import Actor
from divimart.modules.catalog.domain import ImportRow, parse_import
from divimart.modules.catalog.models import (
    Category,
    Product,
    ProductVariant,
    SearchAlias,
    StockMovement,
)


class NameTaken(ApiError):
    status, code = 409, "name_taken"
    title_en = "Another product or pack already uses that short name or SKU."
    title_te = "ఆ చిన్న పేరు లేదా SKU ఇప్పటికే వాడుకలో ఉంది."


class PriceAboveMrp(ApiError):
    status, code = 422, "price_above_mrp"
    title_en = "The price can't be above the MRP."
    title_te = "ధర MRP కంటే ఎక్కువ ఉండకూడదు."


class StockBelowReserved(ApiError):
    status, code = 409, "stock_below_reserved"
    title_en = "That is less than customers have already ordered."
    title_te = "కస్టమర్లు ఇప్పటికే ఆర్డర్ చేసిన దానికంటే అది తక్కువ."


@dataclass(frozen=True)
class ShelfProduct:
    product: Product
    category: Category
    variants: Sequence[ProductVariant]
    aliases: Sequence[str]


async def list_for_admin(
    session: AsyncSession, *, q: str | None, cursor: UUID | None, limit: int
) -> tuple[list[ShelfProduct], UUID | None]:
    """Also the products that are not on sale. The newest first."""
    query = select(Product).order_by(Product.id.desc()).limit(limit + 1)
    if q:
        by_sku = select(ProductVariant.id).where(
            ProductVariant.product_id == Product.id,
            ProductVariant.sku.icontains(q, autoescape=True),
        )
        query = query.where(
            or_(
                Product.name_en.icontains(q, autoescape=True),
                Product.name_te.icontains(q, autoescape=True),
                by_sku.exists(),
            )
        )
    if cursor:
        query = query.where(Product.id < cursor)
    products = (await session.scalars(query)).all()
    page = [await _shelf(session, product) for product in products[:limit]]
    return page, page[-1].product.id if len(products) > limit else None


async def get_for_admin(session: AsyncSession, product_id: UUID) -> ShelfProduct:
    return await _shelf(session, await _get(session, Product, product_id))


async def set_category_cod(
    session: AsyncSession, *, actor: Actor, category_id: UUID, cod_eligible: bool
) -> None:
    """Orders already placed keep the rule they were placed under."""
    category = await _get(session, Category, category_id)
    _change(session, actor, "category", category, {"cod_eligible": cod_eligible})


async def create_product(
    session: AsyncSession, *, actor: Actor, values: Mapping[str, Any], aliases: Sequence[str]
) -> Product:
    await _get(session, Category, values["category_id"])
    product = Product(**values)
    session.add(product)
    await _flush(session)
    await _replace_aliases(session, product.id, aliases)
    _created(session, actor, "product", product.id, values)
    return product


async def update_product(
    session: AsyncSession,
    *,
    actor: Actor,
    product_id: UUID,
    values: Mapping[str, Any],
    aliases: Sequence[str] | None,
) -> None:
    product = await _get(session, Product, product_id)
    if "category_id" in values:
        await _get(session, Category, values["category_id"])
    _change(session, actor, "product", product, values)
    if aliases is not None:
        await _replace_aliases(session, product.id, aliases)
    await _flush(session)


async def create_variant(
    session: AsyncSession, *, actor: Actor, product_id: UUID, values: Mapping[str, Any]
) -> ProductVariant:
    await _get(session, Product, product_id)
    _check_price(values["price_paise"], values["mrp_paise"])
    variant = ProductVariant(product_id=product_id, reserved_qty=0, **values)
    session.add(variant)
    await _flush(session)
    _move_stock(session, variant, 0, variant.stock_qty, "receive")
    _created(session, actor, "product_variant", variant.id, values)
    return variant


async def update_variant(
    session: AsyncSession, *, actor: Actor, variant_id: UUID, values: Mapping[str, Any]
) -> None:
    """`stock_qty` is what a count of the shelf found, reserved packs included."""
    variant = await _get(session, ProductVariant, variant_id)
    _check_price(
        values.get("price_paise", variant.price_paise), values.get("mrp_paise", variant.mrp_paise)
    )
    before = variant.stock_qty
    if values.get("stock_qty", before) < variant.reserved_qty:
        raise StockBelowReserved
    _change(session, actor, "product_variant", variant, values)
    _move_stock(session, variant, before, variant.stock_qty, "adjust")
    await _flush(session)


@dataclass(frozen=True)
class ImportChange:
    line: int
    sku: str
    is_new: bool
    before: dict[str, Any]
    after: dict[str, Any]


@dataclass(frozen=True)
class ImportResult:
    changes: list[ImportChange]
    errors: list[tuple[int, str]]
    unchanged_count: int


async def import_price_list(session: AsyncSession, *, actor: Actor, text: str) -> ImportResult:
    """Makes the changes in this transaction. For a dry run the caller simply does not save them.

    Any mistake in the file means nothing is changed at all.
    """
    parsed = parse_import(text)
    categories = {c.slug: c for c in await session.scalars(select(Category))}
    errors = list(parsed.errors)
    errors += [
        (row.line, f"category: use one of {', '.join(sorted(categories))}")
        for row in parsed.rows
        if row.category not in categories
    ]
    if errors:
        return ImportResult([], sorted(errors), 0)

    products = {
        p.slug: p
        for p in await session.scalars(
            select(Product).where(Product.slug.in_({row.product for row in parsed.rows}))
        )
    }
    variants = {
        v.sku: v
        for v in await session.scalars(
            select(ProductVariant)
            .where(ProductVariant.sku.in_({row.sku for row in parsed.rows}))
            .order_by(ProductVariant.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    }
    changes, unchanged = [], 0
    for row in parsed.rows:
        product = products.get(row.product)
        if product is None:
            product = products[row.product] = await create_product(
                session,
                actor=actor,
                values={
                    "category_id": categories[row.category].id,
                    "slug": row.product,
                    "name_en": row.name_en,
                    "name_te": row.name_te,
                    "active": True,
                },
                aliases=(),
            )
        else:
            names = {
                "category_id": categories[row.category].id,
                "name_en": row.name_en,
                "name_te": row.name_te,
            }
            _change(session, actor, "product", product, names)
        variant = variants.get(row.sku)
        values = _variant_values(row)
        if variant is None:
            await create_variant(session, actor=actor, product_id=product.id, values=values)
            changes.append(ImportChange(row.line, row.sku, True, {}, _shown(values)))
            continue
        if variant.product_id != product.id:
            errors.append((row.line, "sku: belongs to another product"))
            continue
        if row.stock < variant.reserved_qty:
            errors.append((row.line, f"stock: {variant.reserved_qty} are already ordered"))
            continue
        old = {name: getattr(variant, name) for name in values}
        await update_variant(session, actor=actor, variant_id=variant.id, values=values)
        differing = [name for name in _shown(values) if old[name] != values[name]]
        if differing:
            changes.append(
                ImportChange(
                    row.line,
                    row.sku,
                    False,
                    {name: old[name] for name in differing},
                    {name: values[name] for name in differing},
                )
            )
        else:
            unchanged += 1
    if errors:
        return ImportResult([], sorted(errors), 0)
    return ImportResult(changes, [], unchanged)


def _variant_values(row: ImportRow) -> dict[str, Any]:
    return {
        "sku": row.sku,
        "pack_label_en": row.pack_en,
        "pack_label_te": row.pack_te,
        "unit": row.unit,
        "pack_qty": row.pack_qty,
        "mrp_paise": row.mrp_paise,
        "price_paise": row.price_paise,
        "stock_qty": row.stock,
    }


def _shown(values: Mapping[str, Any]) -> dict[str, Any]:
    """What the owner checks in the dry run: money and stock."""
    return {name: values[name] for name in ("mrp_paise", "price_paise", "stock_qty")}


async def _get[T](session: AsyncSession, model: type[T], row_id: UUID) -> T:
    found = await session.get(model, row_id, with_for_update=True, populate_existing=True)
    if found is None:
        raise NotFound
    return found


async def _shelf(session: AsyncSession, product: Product) -> ShelfProduct:
    variants = await session.scalars(
        select(ProductVariant)
        .where(ProductVariant.product_id == product.id)
        .order_by(ProductVariant.price_paise, ProductVariant.id)
    )
    aliases = await session.scalars(
        select(SearchAlias.alias)
        .where(SearchAlias.product_id == product.id)
        .order_by(SearchAlias.alias)
    )
    category = await session.get_one(Category, product.category_id)
    return ShelfProduct(product, category, variants.all(), aliases.all())


async def _replace_aliases(session: AsyncSession, product_id: UUID, aliases: Sequence[str]) -> None:
    wanted = {alias.strip().lower() for alias in aliases if alias.strip()}
    kept = {
        row.alias: row
        for row in await session.scalars(
            select(SearchAlias).where(SearchAlias.product_id == product_id)
        )
    }
    for alias, row in kept.items():
        if alias not in wanted:
            await session.delete(row)
    for alias in sorted(wanted - kept.keys()):
        session.add(SearchAlias(product_id=product_id, alias=alias))


def _check_price(price_paise: int, mrp_paise: int) -> None:
    if price_paise > mrp_paise:
        raise PriceAboveMrp


def _move_stock(
    session: AsyncSession, variant: ProductVariant, before: int, after: int, kind: str
) -> None:
    if before != after:
        session.add(StockMovement(variant_id=variant.id, kind=kind, qty=abs(after - before)))


def _change(
    session: AsyncSession,
    actor: Actor,
    entity: str,
    row: Category | Product | ProductVariant,
    values: Mapping[str, Any],
) -> None:
    before = {name: getattr(row, name) for name in values if getattr(row, name) != values[name]}
    if not before:
        return
    for name in before:
        setattr(row, name, values[name])
    audit.record(
        session,
        actor=actor,
        action=f"{entity}.changed",
        entity=entity,
        entity_id=row.id,
        before=before,
        after={name: values[name] for name in before},
    )


def _created(
    session: AsyncSession, actor: Actor, entity: str, row_id: UUID, values: Mapping[str, Any]
) -> None:
    audit.record(
        session,
        actor=actor,
        action=f"{entity}.created",
        entity=entity,
        entity_id=row_id,
        after=values,
    )


async def _flush(session: AsyncSession) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        raise NameTaken from exc
