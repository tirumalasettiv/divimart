"""Every log line is JSON and passes through redaction, so personal data never reaches a log.

Standard library loggers (uvicorn included) use the same pipeline as structlog.
"""

import logging
import re
import sys
from collections.abc import Mapping
from dataclasses import fields, is_dataclass

import structlog
from pydantic import BaseModel
from structlog.typing import EventDict, Processor, WrappedLogger

_REDACTED = "[redacted]"
_MOBILE_KEY_WORDS = frozenset({"mobile", "phone", "whatsapp"})
_SECRET_KEY_WORDS = frozenset(
    {
        "address",
        "auth",
        "authorization",
        "cookie",
        "jwt",
        "otp",
        "password",
        "pepper",
        "private",
        "secret",
        "signature",
        "token",
        "upi",
        "vpa",
    }
)
_KEY_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")

_AUTH_SCHEME = re.compile(r"\b(Bearer|Basic)\s+[^\s\"',]+", re.IGNORECASE)
_URL_PASSWORD = re.compile(r"(://[^\s/:@]*:)[^\s/]+@")
# Also reads lists, dicts, and Postgres errors such as "Key (otp, user_id)=(123456, 1) exists".
_SECRET_ASSIGNMENT = re.compile(
    rf"([\w-]{{0,40}}(?:{'|'.join(sorted(_SECRET_KEY_WORDS))})[\w-]{{0,40}}"
    r"\\?[\"']?(?:,[\w\s,-]{0,80})?\)?\s*(?:=|:|%3D)\s*)"
    r"(?:\([^)]*\)|\[[^\]]*\]|\{[^}]*\}|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|\\?[\"']?[^\s&\"',;}\\]+)",
    re.IGNORECASE,
)
# No letter or digit on either side, so digits inside UUIDs and longer ids are left alone. Logged
# URLs are percent-encoded, so "%2B" may come first and "%20" or "+" may stand for a space.
_SEPARATOR = r"(?:[ +-]|%20)?"
_INDIAN_MOBILE = re.compile(
    r"(?:(?<![^\W_])|(?<=%[0-9A-Fa-f]{2}))"
    rf"(?:\+?91{_SEPARATOR}|0)?[6-9]\d{{4}}{_SEPARATOR}\d(?P<last_four>\d{{4}})(?![^\W_])"
)


def _key_words(key: str) -> set[str]:
    """Words in snake_case, kebab-case or camelCase, with plurals also in the singular."""
    words = {word.lower() for word in _KEY_WORD.findall(key)}
    return words | {word.removesuffix(end) for word in words for end in ("s", "es")}


def mask_mobile(value: object) -> str:
    digits = re.sub(r"\D", "", str(value))
    return f"******{digits[-4:]}" if len(digits) > 4 else _REDACTED


def _scrub_text(text: str) -> str:
    text = _AUTH_SCHEME.sub(rf"\1 {_REDACTED}", text)
    text = _URL_PASSWORD.sub(rf"\1{_REDACTED}@", text)
    text = _SECRET_ASSIGNMENT.sub(rf"\1{_REDACTED}", text)
    return _INDIAN_MOBILE.sub(r"******\g<last_four>", text)


def _redact_value(key: str, value: object) -> object:
    words = _key_words(key)
    if value is None:
        return None
    if words & _SECRET_KEY_WORDS:
        return _REDACTED
    if isinstance(value, BaseModel):
        value = dict(value)
    elif is_dataclass(value):
        value = {field.name: getattr(value, field.name) for field in fields(value)}
    if isinstance(value, Mapping):
        return {_scrub_text(str(k)): _redact_value(str(k), v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [_redact_value(key, item) for item in value]
    if words & _MOBILE_KEY_WORDS:
        return mask_mobile(value)
    if isinstance(value, bool | int | float):
        return value
    return _scrub_text(str(value))


def redact_fields(fields_by_name: Mapping[str, object]) -> dict[str, object]:
    return {key: _redact_value(key, value) for key, value in fields_by_name.items()}


def redact(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    return redact_fields(event_dict)


def configure_logging(level: str) -> None:
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.format_exc_info,
                redact,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # uvicorn installs its own plain-text handlers, which would bypass redaction.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    # These log raw URLs, and a URL path can itself hold a secret (the SMS webhook token).
    # AccessLogMiddleware logs the route template instead.
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
