from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query

from divimart.core.deps import ADMIN, ActorDep, SessionDep
from divimart.core.types import Page
from divimart.modules.catalog import admin_service as catalog
from divimart.modules.catalog import service as shelf
from divimart.modules.catalog.models import ProductVariant
from divimart.modules.catalog.schemas import (
    AdminCategoryOut,
    AdminProductOut,
    AdminVariantOut,
    CategoryUpdate,
    ImportChangeOut,
    ImportErrorOut,
    ImportIn,
    ImportOut,
    ProductIn,
    ProductUpdate,
    Unit,
    VariantIn,
    VariantUpdate,
)
from divimart.modules.media import service as media

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[ADMIN])


@router.get("/categories")
async def list_all_categories(session: SessionDep) -> list[AdminCategoryOut]:
    return [AdminCategoryOut.model_validate(c) for c in await shelf.list_categories(session)]


@router.patch("/categories/{category_id}", status_code=204)
async def update_category(
    session: SessionDep, actor: ActorDep, category_id: UUID, body: CategoryUpdate
) -> None:
    await catalog.set_category_cod(
        session, actor=actor, category_id=category_id, cod_eligible=body.cod_eligible
    )
    await session.commit()


@router.get("/products")
async def list_all_products(
    session: SessionDep,
    q: Annotated[str | None, Query(min_length=2, max_length=60)] = None,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[AdminProductOut]:
    found, next_cursor = await catalog.list_for_admin(session, q=q, cursor=cursor, limit=limit)
    return Page(
        items=[_product_out(product) for product in found],
        next_cursor=str(next_cursor) if next_cursor else None,
    )


@router.post("/products", status_code=201)
async def create_product(session: SessionDep, actor: ActorDep, body: ProductIn) -> AdminProductOut:
    if body.image_id:
        await media.check_product_picture(session, body.image_id)
    product = await catalog.create_product(
        session,
        actor=actor,
        values=body.model_dump(exclude={"aliases"}),
        aliases=body.aliases,
    )
    await session.commit()
    return _product_out(await catalog.get_for_admin(session, product.id))


# Before "/products/{product_id}", which would take "import" for an id.
@router.post("/products/import")
async def import_products(session: SessionDep, actor: ActorDep, body: ImportIn) -> ImportOut:
    """The owner's price list. A dry run shows what would change and saves nothing. A file with any
    mistake changes nothing.
    """
    result = await catalog.import_price_list(session, actor=actor, text=body.csv)
    is_saved = not body.is_dry_run and not result.errors
    if is_saved:
        await session.commit()
    else:
        await session.rollback()
    return ImportOut(
        is_saved=is_saved,
        changes=[
            ImportChangeOut(
                line=change.line,
                sku=change.sku,
                is_new=change.is_new,
                mrp_before_paise=change.before.get("mrp_paise"),
                mrp_after_paise=change.after.get("mrp_paise"),
                price_before_paise=change.before.get("price_paise"),
                price_after_paise=change.after.get("price_paise"),
                stock_before_qty=change.before.get("stock_qty"),
                stock_after_qty=change.after.get("stock_qty"),
            )
            for change in result.changes
        ],
        errors=[ImportErrorOut(line=line, problem=problem) for line, problem in result.errors],
        unchanged_count=result.unchanged_count,
    )


@router.get("/products/{product_id}")
async def get_any_product(session: SessionDep, product_id: UUID) -> AdminProductOut:
    return _product_out(await catalog.get_for_admin(session, product_id))


@router.patch("/products/{product_id}", status_code=204)
async def update_product(
    session: SessionDep, actor: ActorDep, product_id: UUID, body: ProductUpdate
) -> None:
    if body.image_id:
        await media.check_product_picture(session, body.image_id)
    values = body.model_dump(exclude_unset=True, exclude={"aliases"})
    # Nothing is a real choice for these two; for the rest it means "not sent".
    values = {
        name: value
        for name, value in values.items()
        if value is not None or name in ("cod_eligible_override", "image_id")
    }
    await catalog.update_product(
        session, actor=actor, product_id=product_id, values=values, aliases=body.aliases
    )
    await session.commit()


@router.post("/products/{product_id}/variants", status_code=201)
async def create_variant(
    session: SessionDep, actor: ActorDep, product_id: UUID, body: VariantIn
) -> AdminVariantOut:
    variant = await catalog.create_variant(
        session, actor=actor, product_id=product_id, values=body.model_dump()
    )
    await session.commit()
    return _variant_out(variant)


@router.patch("/variants/{variant_id}", status_code=204)
async def update_variant(
    session: SessionDep, actor: ActorDep, variant_id: UUID, body: VariantUpdate
) -> None:
    values = {
        name: value
        for name, value in body.model_dump(exclude_unset=True).items()
        if value is not None or name in ("note_en", "note_te")
    }
    await catalog.update_variant(session, actor=actor, variant_id=variant_id, values=values)
    await session.commit()


def _product_out(found: catalog.ShelfProduct) -> AdminProductOut:
    product, category = found.product, found.category
    override = product.cod_eligible_override
    return AdminProductOut(
        id=product.id,
        category_id=category.id,
        slug=product.slug,
        name_en=product.name_en,
        name_te=product.name_te,
        cod_eligible_override=override,
        cod_eligible=category.cod_eligible if override is None else override,
        active=product.active,
        image_id=product.image_id,
        aliases=list(found.aliases),
        variants=[_variant_out(variant) for variant in found.variants],
    )


def _variant_out(variant: ProductVariant) -> AdminVariantOut:
    return AdminVariantOut(
        id=variant.id,
        sku=variant.sku,
        pack_label_en=variant.pack_label_en,
        pack_label_te=variant.pack_label_te,
        note_en=variant.note_en,
        note_te=variant.note_te,
        unit=cast(Unit, variant.unit),
        pack_qty=variant.pack_qty,
        mrp_paise=variant.mrp_paise,
        price_paise=variant.price_paise,
        stock_qty=variant.stock_qty,
        reserved_qty=variant.reserved_qty,
        active=variant.active,
    )
