"""Which request the code is running for, so logs and audit entries can name it."""

import ipaddress
from contextvars import ContextVar
from dataclasses import dataclass

from starlette.requests import HTTPConnection


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    ip: str | None


# Empty in the worker, where the system acts by itself.
current_request: ContextVar[RequestContext | None] = ContextVar("current_request", default=None)


def client_ip(connection: HTTPConnection, trusted_proxy_hops: int) -> str:
    """The address the outermost trusted proxy saw. Anything before that a caller can make up."""
    forwarded = [p.strip() for p in connection.headers.get("x-forwarded-for", "").split(",")]
    if trusted_proxy_hops and len(forwarded) >= trusted_proxy_hops:
        return forwarded[-trusted_proxy_hops]
    return connection.client.host if connection.client else "0.0.0.0"  # noqa: S104


def valid_ip(text: str) -> str | None:
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return None
