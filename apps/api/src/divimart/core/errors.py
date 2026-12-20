"""Every error leaves the API as RFC 9457 problem+json.

`title` is a full sentence the web shows word for word, in the language of `Accept-Language`.
`code` is stable and is what the web branches on.
"""

from collections.abc import Mapping
from typing import Any, ClassVar

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

log = structlog.stdlib.get_logger()


class ProblemOut(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    code: str


class ApiError(Exception):
    status: ClassVar[int]
    code: ClassVar[str]
    title_en: ClassVar[str]
    title_te: ClassVar[str]

    def __init__(self, *, extra: Mapping[str, Any] | None = None, **words: Mapping[str, str]):
        """`words` fill the title, each given per language. `extra` fields join the body."""
        super().__init__(self.code)
        self.extra = dict(extra or {})
        self._words = words

    def title(self, language: str) -> str:
        template = self.title_te if language == "te" else self.title_en
        return template.format(**{k: v[language] for k, v in self._words.items()})


class NotSignedIn(ApiError):
    status, code = 401, "not_signed_in"
    title_en = "Please log in to continue."
    title_te = "కొనసాగడానికి లాగిన్ అవ్వండి."


class InsufficientRole(ApiError):
    status, code = 403, "insufficient_role"
    title_en = "You don't have access to this."
    title_te = "దీన్ని చూడటానికి మీకు అనుమతి లేదు."


class NotFound(ApiError):
    status, code = 404, "not_found"
    title_en = "We couldn't find that."
    title_te = "అది కనబడలేదు."


class InvalidTransition(ApiError):
    status, code = 409, "invalid_transition"
    title_en = "That can't be done at this stage."
    title_te = "ఈ దశలో అది చేయడం కుదరదు."


class IdempotencyKeyReused(ApiError):
    status, code = 409, "idempotency_key_reused"
    title_en = "This request was already used for something else. Please try again."
    title_te = "ఈ అభ్యర్థన ఇప్పటికే వేరే పనికి వాడబడింది. మళ్లీ ప్రయత్నించండి."


_GENERIC = {
    404: ("not_found", NotFound.title_en, NotFound.title_te),
    422: (
        "validation_failed",
        "Please check the details and try again.",
        "వివరాలు సరిచూసి మళ్లీ ప్రయత్నించండి.",
    ),
    500: (
        "internal_error",
        "Something went wrong. Please try again.",
        "ఏదో పొరపాటు జరిగింది. మళ్లీ ప్రయత్నించండి.",
    ),
}


def request_language(request: Request) -> str:
    return "te" if request.headers.get("accept-language", "").lower().startswith("te") else "en"


def _problem(
    status: int,
    code: str,
    title: str,
    extra: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ProblemOut(title=title, status=status, code=code).model_dump() | dict(extra or {})
    return JSONResponse(
        body, status_code=status, headers=headers, media_type="application/problem+json"
    )


def _generic(
    request: Request,
    status: int,
    extra: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    code, english, telugu = _GENERIC.get(status, (f"http_{status}", *_GENERIC[500][1:]))
    title = telugu if request_language(request) == "te" else english
    return _problem(status, code, title, extra, headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _problem(exc.status, exc.code, exc.title(request_language(request)), exc.extra)

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only where it failed, never `input`: that would echo a password or an address back.
        fields = [".".join(str(part) for part in error["loc"]) for error in exc.errors()]
        return _generic(request, 422, {"fields": fields})

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return _generic(request, exc.status_code, headers=exc.headers)

    @app.exception_handler(Exception)
    async def handle_crash(request: Request, exc: Exception) -> JSONResponse:
        log.error("divimart.http.crashed", exc_info=exc)
        return _generic(request, 500)
