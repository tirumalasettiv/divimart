from fastapi.testclient import TestClient

from divimart.core.config import Settings
from divimart.main import create_app


def test_healthz_reports_the_process_is_alive() -> None:
    client = TestClient(create_app(Settings(_env_file=None, app_env="dev")))

    response = client.get("/api/v1/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
