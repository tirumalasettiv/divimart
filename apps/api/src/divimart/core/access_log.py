"""One log line per request, naming the route template and never the URL.

A URL can carry personal data in its query and a secret in its path (the SMS webhook token).
"""

import time
from uuid import uuid4

import structlog
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from divimart.core.request_context import RequestContext, client_ip, current_request, valid_ip

log = structlog.stdlib.get_logger()


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp, trusted_proxy_hops: int = 0) -> None:
        self.app = app
        self._hops = trusted_proxy_hops

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status = 500
        # Made here and never taken from the caller, who could otherwise write into our records.
        request_id = uuid4().hex
        ip = valid_ip(client_ip(HTTPConnection(scope), self._hops))
        context = current_request.set(RequestContext(request_id, ip))

        async def send_and_note_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-Id"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_and_note_status)
        finally:
            log.info(
                "divimart.http.request",
                request_id=request_id,
                method=scope["method"],
                route=getattr(scope.get("route"), "path", "unmatched"),
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
            current_request.reset(context)
