from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from divimart.core.deps import PUBLIC, SessionDep

router = APIRouter(tags=["health"], dependencies=[PUBLIC])


class HealthOut(BaseModel):
    status: Literal["ok"]


@router.get("/healthz")
async def get_health() -> HealthOut:
    """The process is alive."""
    return HealthOut(status="ok")


@router.get("/readyz")
async def get_readiness(session: SessionDep) -> HealthOut:
    """The process can reach its database."""
    await session.execute(text("SELECT 1"))
    return HealthOut(status="ok")
