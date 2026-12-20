"""Settings come from environment variables only; a missing or invalid value stops the process."""

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[5]

_REQUIRED_OUTSIDE_DEV = (
    "database_url",
    "database_migration_url",
    "jwt_private_key",
    "otp_pepper",
    "verification_token_secret",
    "razorpay_key_secret",
    "razorpay_webhook_secret",
)


def _new_signing_key() -> SecretStr:
    key = Ed25519PrivateKey.generate()
    return SecretStr(
        key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode("ascii")
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    app_env: Literal["dev", "staging", "prod"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Where customers open the shop, for links in text messages.
    app_base_url: str = "http://localhost:3000"
    # Unset means the pretend one in dev and the real one everywhere else.
    sms_sink: Literal["log", "msg91"] | None = None

    # psycopg 3 for everything: the job queue needs it to join the app's transactions (ADR 0004).
    database_url: SecretStr = SecretStr("")
    database_migration_url: SecretStr = SecretStr("")
    database_pool_size: int = 10

    jwt_private_key: SecretStr = SecretStr("")
    jwt_access_ttl_seconds: int = 900
    refresh_token_ttl_days: int = 30
    otp_pepper: SecretStr = SecretStr("")
    verification_token_secret: SecretStr = SecretStr("")
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 45
    otp_max_per_hour_per_ip: int = 20
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    # How many proxies in front of the API add to X-Forwarded-For. 0 trusts only the connection.
    trusted_proxy_hops: int = 0

    payment_provider: Literal["simulated", "razorpay"] | None = None
    razorpay_key_id: str = ""
    razorpay_key_secret: SecretStr = SecretStr("")
    razorpay_webhook_secret: SecretStr = SecretStr("")
    payment_pending_ttl_minutes: int = 15

    # Empty on AWS. The second is how a browser reaches the same server, if that differs.
    s3_endpoint_url: str | None = None
    s3_browser_endpoint_url: str | None = None
    s3_region: str = "ap-south-1"
    s3_bucket_public_media: str = "divimart-dev-media-public"
    s3_bucket_private_media: str = "divimart-dev-media-private"

    @model_validator(mode="after")
    def _keep_the_sms_file_in_dev(self) -> Self:
        if self.sms_sink == "log" and self.app_env != "dev":
            raise ValueError("SMS_SINK=log is only allowed when APP_ENV=dev")
        return self

    @model_validator(mode="after")
    def _keep_pretend_payments_in_dev(self) -> Self:
        if self.payment_provider == "simulated" and self.app_env != "dev":
            raise ValueError("PAYMENT_PROVIDER=simulated is only allowed when APP_ENV=dev")
        return self

    @model_validator(mode="after")
    def _require_secrets_outside_dev(self) -> Self:
        """Dev gets throwaway values, so no secret is ever written down for a laptop.

        They change on every restart: access tokens and pending codes stop working, while sign-ins
        survive because refresh tokens are stored hashed without a key.
        """
        if self.app_env != "dev":
            missing = [n for n in _REQUIRED_OUTSIDE_DEV if not getattr(self, n).get_secret_value()]
            if missing:
                raise ValueError(f"missing settings: {', '.join(n.upper() for n in missing)}")
            self.sms_sink = self.sms_sink or "msg91"
            self.payment_provider = self.payment_provider or "razorpay"
            return self
        self.sms_sink = self.sms_sink or "log"
        self.payment_provider = self.payment_provider or "simulated"
        self.s3_endpoint_url = self.s3_endpoint_url or "http://localhost:9000"
        host = "localhost:5432/divimart"
        dev_values = {
            "database_url": SecretStr(f"postgresql+psycopg://divimart_app@{host}"),
            "database_migration_url": SecretStr(f"postgresql+psycopg://divimart_owner@{host}"),
            "jwt_private_key": _new_signing_key(),
            "otp_pepper": SecretStr(secrets.token_urlsafe(32)),
            "verification_token_secret": SecretStr(secrets.token_urlsafe(32)),
            "razorpay_key_secret": SecretStr(secrets.token_urlsafe(32)),
            "razorpay_webhook_secret": SecretStr(secrets.token_urlsafe(32)),
        }
        for name, value in dev_values.items():
            if not getattr(self, name).get_secret_value():
                setattr(self, name, value)
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
