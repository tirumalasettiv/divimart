"""Writes the API contract the web client is generated from: `make api-client`."""

import json
from pathlib import Path

from divimart.core.config import REPO_ROOT, Settings
from divimart.main import create_app

CONTRACT = REPO_ROOT / "packages" / "api-contract" / "openapi.json"


def render() -> str:
    # Dev settings, so the contract includes the simulated payment route the laptop uses.
    app = create_app(Settings(_env_file=None, app_env="dev"))
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def write(path: Path = CONTRACT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(), encoding="utf-8")


if __name__ == "__main__":
    write()
