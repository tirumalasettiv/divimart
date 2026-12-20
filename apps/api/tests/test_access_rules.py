"""Every route must say who may call it."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from httpx2 import ASGITransport, AsyncClient
from starlette.routing import BaseRoute

from divimart.core.config import Settings
from divimart.core.db_types import Role
from divimart.core.deps import CUSTOMER, PUBLIC, AccessRule, require_roles
from divimart.core.security import Actor
from divimart.main import create_app


def api_routes(routes: list[BaseRoute]) -> Iterator[APIRoute]:
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif router := getattr(route, "original_router", None):
            yield from api_routes(router.routes)


def has_access_rule(dependant: Dependant) -> bool:
    return isinstance(dependant.call, AccessRule) or any(
        has_access_rule(child) for child in dependant.dependencies
    )


def routes_without_a_rule(routes: list[BaseRoute]) -> list[str]:
    return [route.path for route in api_routes(routes) if not has_access_rule(route.dependant)]


@pytest.fixture
def offline_app() -> FastAPI:
    return create_app(Settings(_env_file=None, app_env="dev"))


def test_every_route_says_who_may_call_it(offline_app: FastAPI) -> None:
    assert len(list(api_routes(offline_app.routes))) >= 2
    assert routes_without_a_rule(offline_app.routes) == []


def test_a_route_that_says_nothing_is_caught() -> None:
    router = APIRouter()

    @router.get("/open", dependencies=[PUBLIC])
    async def open_route() -> None: ...

    @router.get("/forgotten")
    async def forgotten() -> None: ...

    assert routes_without_a_rule(router.routes) == ["/forgotten"]


def test_a_rule_with_no_roles_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one role"):
        require_roles()


@pytest.mark.parametrize(
    ("role", "status", "code"),
    [
        (None, 401, "not_signed_in"),
        (Role.ADMIN, 403, "insufficient_role"),
        (Role.CUSTOMER, 204, ""),
    ],
)
async def test_only_the_named_roles_get_in(
    offline_app: FastAPI, role: Role | None, status: int, code: str
) -> None:
    @offline_app.get("/customers-only", dependencies=[CUSTOMER], status_code=204)
    async def customers_only() -> None: ...

    headers = {}
    if role:
        actor = Actor(user_id=uuid4(), role=role)
        token = offline_app.state.access_tokens.issue(actor, session_id=uuid4())
        headers["Authorization"] = f"Bearer {token}"
    async with AsyncClient(
        transport=ASGITransport(app=offline_app), base_url="http://test"
    ) as client:
        response = await client.get("/customers-only", headers=headers)

    assert response.status_code == status
    if code:
        assert response.json()["code"] == code


async def test_a_token_from_another_server_is_refused(offline_app: FastAPI) -> None:
    other = create_app(Settings(_env_file=None, app_env="dev"))
    actor = Actor(user_id=uuid4(), role=Role.CUSTOMER)
    token = other.state.access_tokens.issue(actor, session_id=uuid4())

    @offline_app.get("/customers-only", dependencies=[CUSTOMER])
    async def customers_only() -> None: ...

    async with AsyncClient(
        transport=ASGITransport(app=offline_app), base_url="http://test"
    ) as client:
        response = await client.get("/customers-only", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
