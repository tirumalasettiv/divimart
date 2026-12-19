import json
import logging
from contextlib import redirect_stdout
from io import StringIO
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from divimart.core.config import Settings
from divimart.main import create_app


@pytest.fixture
def output() -> StringIO:
    return StringIO()


@pytest.fixture
def app(output: StringIO) -> FastAPI:
    with redirect_stdout(output):
        app = create_app(Settings(_env_file=None, app_env="dev"))

    @app.post("/hooks/{token}")
    async def receive_hook(token: str) -> None: ...

    @app.get("/broken")
    async def fail() -> None:
        raise RuntimeError("boom")

    return app


def requests_logged(output: StringIO) -> list[dict[str, Any]]:
    lines = [json.loads(line) for line in output.getvalue().splitlines()]
    return [line for line in lines if line["event"] == "divimart.http.request"]


def test_a_request_is_logged_by_route_not_by_url(app: FastAPI, output: StringIO) -> None:
    TestClient(app).post("/hooks/s3cr3t-token?page=s3cr3t-query")

    [line] = requests_logged(output)
    assert (line["method"], line["route"], line["status"]) == ("POST", "/hooks/{token}", 200)
    assert line["duration_ms"] >= 0
    assert "s3cr3t" not in output.getvalue()


def test_the_shared_api_prefix_is_left_out(app: FastAPI, output: StringIO) -> None:
    TestClient(app).get("/api/v1/healthz")

    assert requests_logged(output)[0]["route"] == "/healthz"


def test_an_unknown_path_is_not_logged(app: FastAPI, output: StringIO) -> None:
    TestClient(app).get("/hooks-typo/s3cr3t-token")

    [line] = requests_logged(output)
    assert (line["route"], line["status"]) == ("unmatched", 404)
    assert "s3cr3t" not in output.getvalue()


def test_a_crash_is_logged_as_500(app: FastAPI, output: StringIO) -> None:
    TestClient(app, raise_server_exceptions=False).get("/broken")

    assert requests_logged(output)[0]["status"] == 500


def test_raw_uvicorn_access_lines_are_never_written(app: FastAPI, output: StringIO) -> None:
    logging.getLogger("uvicorn.access").info("POST /hooks/s3cr3t-token")

    assert "s3cr3t" not in output.getvalue()
