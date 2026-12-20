import pytest
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from pydantic import BaseModel

from divimart.core.config import Settings
from divimart.core.deps import PUBLIC
from divimart.core.errors import NotFound
from divimart.main import create_app


class SignupIn(BaseModel):
    password: int


@pytest.fixture
async def client() -> AsyncClient:
    app: FastAPI = create_app(Settings(_env_file=None, app_env="dev"))

    @app.get("/missing", dependencies=[PUBLIC])
    async def missing() -> None:
        raise NotFound

    @app.get("/broken", dependencies=[PUBLIC])
    async def broken() -> None:
        raise RuntimeError("secret detail")

    @app.post("/signup", dependencies=[PUBLIC])
    async def signup(body: SignupIn) -> None: ...

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_an_error_is_problem_json_with_a_stable_code(client: AsyncClient) -> None:
    response = await client.get("/missing")

    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "We couldn't find that.",
        "status": 404,
        "code": "not_found",
    }


async def test_the_title_follows_the_readers_language(client: AsyncClient) -> None:
    response = await client.get("/missing", headers={"Accept-Language": "te"})

    assert response.json()["title"] == "అది కనబడలేదు."


async def test_an_unknown_address_is_problem_json_too(client: AsyncClient) -> None:
    response = await client.get("/nowhere")

    assert (response.status_code, response.json()["code"]) == (404, "not_found")


async def test_a_crash_says_nothing_about_its_cause(client: AsyncClient) -> None:
    response = await client.get("/broken")

    assert (response.status_code, response.json()["code"]) == (500, "internal_error")
    assert "secret" not in response.text


async def test_a_rejected_body_names_the_field_but_never_repeats_its_value(
    client: AsyncClient,
) -> None:
    response = await client.post("/signup", json={"password": "hunter2"})

    assert response.status_code == 422
    assert response.json()["fields"] == ["body.password"]
    assert "hunter2" not in response.text
