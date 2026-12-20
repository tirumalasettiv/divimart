import json
import logging
from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from typing import Any
from uuid import UUID

import pytest
import structlog
from pydantic import BaseModel

from divimart.core.logging import configure_logging

MOBILE = "+919848000001"


@pytest.fixture
def output() -> StringIO:
    """What the process would write to stdout."""
    buffer = StringIO()
    with redirect_stdout(buffer):
        configure_logging("INFO")
    return buffer


def last_line(output: StringIO) -> dict[str, Any]:
    parsed: dict[str, Any] = json.loads(output.getvalue().splitlines()[-1])
    return parsed


def test_log_lines_are_json_with_level_and_utc_timestamp(
    output: StringIO,
) -> None:
    structlog.get_logger().info("divimart.test.event", order_id="abc")

    line = last_line(output)
    assert line["event"] == "divimart.test.event"
    assert line["order_id"] == "abc"
    assert line["level"] == "info"
    assert line["timestamp"].endswith("Z")


@pytest.mark.parametrize(
    "key", ["mobile", "mobiles", "customerMobile", "phone", "support_phone_e164"]
)
def test_mobile_fields_are_masked_to_the_last_four_digits(key: str, output: StringIO) -> None:
    structlog.get_logger().info("divimart.test.event", **{key: MOBILE})

    assert last_line(output)[key] == "******0001"


@pytest.mark.parametrize(
    "key",
    [
        "otp",
        "password",
        "new_password",
        "refresh_token",
        "razorpay_signature",
        "address",
        "addresses",
        "upi_vpa",
        "set-cookie",
        "x-razorpay-signature",
        "accessToken",
        "msg91_auth_key",
        "jwt_private_key",
    ],
)
def test_secret_and_address_fields_are_removed(key: str, output: StringIO) -> None:
    structlog.get_logger().info("divimart.test.event", **{key: "sensitive-value"})

    assert last_line(output)[key] == "[redacted]"


def test_nested_fields_are_redacted(output: StringIO) -> None:
    structlog.get_logger().info(
        "divimart.test.event", customers=[{"mobile": MOBILE, "otp": "123456", "town": "Repalle"}]
    )

    assert last_line(output)["customers"] == [
        {"mobile": "******0001", "otp": "[redacted]", "town": "Repalle"}
    ]


@pytest.mark.parametrize(
    "written", [MOBILE, "9848000001", "09848000001", "+91 98480 00001", "91-98480-00001"]
)
def test_mobile_numbers_inside_free_text_are_masked(written: str, output: StringIO) -> None:
    structlog.get_logger().info("divimart.test.event", detail=f"no account for {written}.")

    assert last_line(output)["detail"] == "no account for ******0001."


def test_mobile_numbers_joined_to_other_text_are_masked(
    output: StringIO,
) -> None:
    structlog.get_logger().info("divimart.test.event", detail="tel-9848000001-home a_9848000001_b")

    assert last_line(output)["detail"] == "tel-******0001-home a_******0001_b"


def test_mobile_numbers_inside_exceptions_are_masked(output: StringIO) -> None:
    try:
        raise ValueError(f"duplicate key {MOBILE}")
    except ValueError:
        structlog.get_logger().exception("divimart.test.failed")

    line = last_line(output)
    assert "ValueError: duplicate key ******0001" in line["exception"]


@pytest.mark.parametrize(
    "query",
    ["m=%2B919848000001", "m%3D9848000001", "m=%2B91%2098480%2000001", "m=98480+00001"],
)
def test_mobile_numbers_in_urls_are_masked(query: str, output: StringIO) -> None:
    logging.getLogger("uvicorn.error").info("GET /x?%s HTTP/1.1", query)

    event = last_line(output)["event"]
    assert "******0001 HTTP/1.1" in event
    assert "98480" not in event


def test_uvicorn_colour_codes_are_left_out(output: StringIO) -> None:
    logging.getLogger("uvicorn.error").info("Started", extra={"color_message": "\x1b[36mStarted"})

    assert "color_message" not in last_line(output)


def test_standard_library_logs_are_json_and_redacted(output: StringIO) -> None:
    logging.getLogger("uvicorn.error").info("GET /x?mobile=%s", MOBILE)

    assert last_line(output)["event"] == "GET /x?mobile=******0001"


def test_ids_and_amounts_are_left_alone(output: StringIO) -> None:
    order_id = "0197e4a2-7c1b-7000-9848-000001987654"
    structlog.get_logger().info("divimart.test.event", order_id=order_id, total_paise=9848000001)

    line = last_line(output)
    assert line["order_id"] == order_id
    assert line["total_paise"] == 9848000001


@pytest.mark.parametrize(
    "text",
    [
        "GET https://api.test/x?otp=s3cr3t&page=2",
        "GET https://api.test/x?access_token%3Ds3cr3t",
        "Authorization: Bearer s3cr3t",
        'body {"password": "s3cr3t"}',
        "body {'razorpay_signature': 's3cr3t'}",
        "postgresql+psycopg://divimart_app:s3cr3t@db:5432/divimart",
        "postgresql+psycopg://divimart_app:p@s3cr3t@db:5432/divimart",
        "password=['s3cr3t', 'other']",
        'tokens: {"a": "s3cr3t"}',
        "Key (otp)=(s3cr3t) already exists.",
        "Key (user_id, token_hash)=(1, s3cr3t) already exists.",
        "Key (address_line1, id)=(s3cr3t, 1) already exists.",
    ],
)
def test_secrets_inside_free_text_are_removed(text: str, output: StringIO) -> None:
    logging.getLogger("some.library").info(text)

    event = last_line(output)["event"]
    assert "s3cr3t" not in event
    assert "[redacted]" in event


class CustomerModel(BaseModel):
    mobile: str
    otp: str


@dataclass
class CustomerRecord:
    mobile: str
    otp: str


@pytest.mark.parametrize("kind", [CustomerModel, CustomerRecord])
def test_objects_are_redacted_field_by_field(
    kind: type[CustomerModel] | type[CustomerRecord], output: StringIO
) -> None:
    structlog.get_logger().info("divimart.test.event", customer=kind(mobile=MOBILE, otp="123456"))

    assert last_line(output)["customer"] == {"mobile": "******0001", "otp": "[redacted]"}


def test_other_values_are_scrubbed_as_text(output: StringIO) -> None:
    order_id = UUID("0197e4a2-7c1b-7000-9848-000001987654")
    structlog.get_logger().info(
        "divimart.test.event", error=ValueError(f"bad {MOBILE}"), seen={MOBILE}, order_id=order_id
    )

    line = last_line(output)
    assert line["error"] == "bad ******0001"
    assert line["seen"] == ["******0001"]
    assert line["order_id"] == str(order_id)


def test_mobile_numbers_used_as_mapping_keys_are_masked(output: StringIO) -> None:
    structlog.get_logger().info("divimart.test.event", attempts={MOBILE: 3})

    assert last_line(output)["attempts"] == {"******0001": 3}
