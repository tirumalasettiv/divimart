from typing import Literal

import pytest
from pydantic import ValidationError

from divimart.core.config import Settings

DEPLOYED = {
    "DATABASE_URL": "postgresql+psycopg://app@db/divimart",
    "DATABASE_MIGRATION_URL": "postgresql+psycopg://owner@db/divimart",
    "JWT_PRIVATE_KEY": "from-the-vault",
    "OTP_PEPPER": "from-the-vault",
    "VERIFICATION_TOKEN_SECRET": "from-the-vault",
    "RAZORPAY_KEY_SECRET": "from-the-vault",
    "RAZORPAY_WEBHOOK_SECRET": "from-the-vault",
}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "LOG_LEVEL", "SMS_SINK", "PAYMENT_PROVIDER", *DEPLOYED):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def deployed_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in DEPLOYED.items():
        monkeypatch.setenv(name, value)


@pytest.mark.usefixtures("deployed_env")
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


@pytest.mark.usefixtures("deployed_env")
def test_real_sms_is_the_default_so_a_missing_setting_is_noticed() -> None:
    assert Settings(_env_file=None, app_env="staging").sms_sink == "msg91"


def test_sms_can_go_to_a_local_file_in_dev() -> None:
    assert Settings(_env_file=None, app_env="dev", sms_sink="log").sms_sink == "log"


@pytest.mark.parametrize("app_env", ["staging", "prod"])
def test_the_sms_file_is_refused_outside_dev(app_env: Literal["staging", "prod"]) -> None:
    with pytest.raises(ValidationError, match="SMS_SINK=log"):
        Settings(_env_file=None, app_env=app_env, sms_sink="log")


@pytest.mark.parametrize("name", sorted(DEPLOYED))
@pytest.mark.usefixtures("deployed_env")
def test_a_missing_secret_stops_the_process_outside_dev(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.delenv(name)

    with pytest.raises(ValidationError, match=name):
        Settings(_env_file=None, app_env="prod")


def test_dev_makes_its_own_secrets_and_they_are_never_shared() -> None:
    first, second = (Settings(_env_file=None, app_env="dev") for _ in range(2))

    assert first.otp_pepper.get_secret_value() != second.otp_pepper.get_secret_value()
    assert first.jwt_private_key.get_secret_value() not in repr(first)


@pytest.mark.parametrize("app_env", ["staging", "prod"])
@pytest.mark.usefixtures("deployed_env")
def test_pretend_payments_are_refused_outside_dev(app_env: Literal["staging", "prod"]) -> None:
    with pytest.raises(ValidationError, match="PAYMENT_PROVIDER=simulated"):
        Settings(_env_file=None, app_env=app_env, payment_provider="simulated")


def test_dev_never_sends_real_sms_or_takes_real_payments_by_default() -> None:
    settings = Settings(_env_file=None, app_env="dev")

    assert (settings.sms_sink, settings.payment_provider) == ("log", "simulated")
