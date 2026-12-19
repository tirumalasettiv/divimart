"""Every log line is JSON and passes through redaction, so personal data never reaches a log.

Standard library loggers (uvicorn included) use the same pipeline as structlog.
"""

import logging
import re
import sys
from typing import Any

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

_REDACTED = "[redacted]"
_MOBILE_KEY_WORDS = frozenset({"mobile", "phone", "whatsapp"})
_SECRET_KEY_WORDS = frozenset(
    {
        "address",
        "authorization",
        "cookie",
        "otp",
        "password",
        "pepper",
        "secret",
        "signature",
        "token",
    }
)
# No letter or digit on either side, so digits inside UUIDs and longer ids are left alone. Access
# logs hold URL-encoded text, so "%2B" may come first and "%20" or "+" may stand for a space.
_SEPARATOR = r"(?:[ +-]|%20)?"
_INDIAN_MOBILE = re.compile(
    r"(?:(?<![^\W_])|(?<=%[0-9A-Fa-f]{2}))"
    rf"(?:\+?91{_SEPARATOR}|0)?[6-9]\d{{4}}{_SEPARATOR}\d(?P<last_four>\d{{4}})(?![^\W_])"
)


def _mask_mobile(value: object) -> str:
    digits = re.sub(r"\D", "", str(value))
    return f"******{digits[-4:]}" if len(digits) > 4 else _REDACTED


def _redact_value(key: str, value: Any) -> Any:
    words = set(key.lower().split("_"))
    if value is None:
        return None
    if words & _SECRET_KEY_WORDS:
        return _REDACTED
    if words & _MOBILE_KEY_WORDS and not isinstance(value, dict | list | tuple):
        return _mask_mobile(value)
    if isinstance(value, dict):
        return {k: _redact_value(str(k), v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redact_value(key, item) for item in value]
    if isinstance(value, str):
        return _INDIAN_MOBILE.sub(lambda match: f"******{match['last_four']}", value)
    return value


def redact(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    return {key: _redact_value(key, value) for key, value in event_dict.items()}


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
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
