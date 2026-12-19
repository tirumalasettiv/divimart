import pytest
from pydantic import ValidationError

from divimart.core.config import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


def test_settings_are_read_from_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    settings = Settings(_env_file=None)

    assert settings.app_env == "staging"
    assert settings.log_level == "WARNING"


def test_missing_app_env_stops_the_process() -> None:
    with pytest.raises(ValidationError, match="app_env"):
        Settings(_env_file=None)


def test_unknown_app_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")

    with pytest.raises(ValidationError, match="app_env"):
        Settings(_env_file=None)
