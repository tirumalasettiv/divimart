from typing import Annotated

from fastapi import APIRouter, Query

from divimart.core.deps import PUBLIC, SessionDep
from divimart.core.types import Page
from divimart.modules.catalog import service
from divimart.modules.catalog.schemas import CategoryOut, ProductOut

router = APIRouter(prefix="/catalog", tags=["catalog"], dependencies=[PUBLIC])


@router.get("/categories")
async def list_categories(session: SessionDep) -> list[CategoryOut]:
    return [CategoryOut.model_validate(c) for c in await service.list_categories(session)]


@router.get("/products")
async def list_products(
    session: SessionDep,
    category: str | None = None,
    q: Annotated[str | None, Query(min_length=2, max_length=60)] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[ProductOut]:
    return await service.list_products(session, category=category, q=q, cursor=cursor, limit=limit)


@router.get("/products/{slug}")
async def get_product(session: SessionDep, slug: str) -> ProductOut:
    return await service.get_product(session, slug)
