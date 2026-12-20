from typing import Annotated, cast

from fastapi import APIRouter, BackgroundTasks, Cookie, Request, Response

from divimart.core.config import Settings
from divimart.core.deps import PUBLIC, SessionDep, SettingsDep
from divimart.core.errors import ApiError, NotSignedIn
from divimart.core.request_context import client_ip
from divimart.core.security import AccessTokens
from divimart.integrations.sms import SmsSender
from divimart.modules.auth import service
from divimart.modules.auth.schemas import (
    AccessTokenOut,
    LoginRequest,
    OtpRequest,
    OtpSentOut,
    OtpVerifiedOut,
    OtpVerifyRequest,
    PasswordResetRequest,
    SignupRequest,
)
from divimart.modules.notifications import service as notifications

REFRESH_COOKIE = "divimart_refresh"
# Holds the role, so the web server can pick the first screen. Grants nothing.
SIGNED_IN_COOKIE = "divimart_signed_in"
_REFRESH_PATH = "/api/v1/auth"

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[PUBLIC])

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE, include_in_schema=False)]


def _signed_in(
    request: Request, response: Response, settings: Settings, session: service.Session
) -> AccessTokenOut:
    max_age = settings.refresh_token_ttl_days * 24 * 60 * 60
    # Browsers drop Secure cookies on plain http, which is what a laptop uses.
    secure = settings.app_env != "dev"
    for name, value, path in (
        (REFRESH_COOKIE, session.refresh_token, _REFRESH_PATH),
        (SIGNED_IN_COOKIE, session.actor.role.value, "/"),
    ):
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            path=path,
            secure=secure,
            httponly=True,
            samesite="strict",
        )
    tokens = cast(AccessTokens, request.app.state.access_tokens)
    return AccessTokenOut(
        access_token=tokens.issue(session.actor, session_id=session.family_id),
        expires_in_seconds=settings.jwt_access_ttl_seconds,
    )


def _forget(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=_REFRESH_PATH)
    response.delete_cookie(SIGNED_IN_COOKIE, path="/")


@router.post("/otp", status_code=202)
async def request_otp(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    body: OtpRequest,
) -> OtpSentOut:
    issued = await service.request_otp(
        session,
        settings,
        mobile=body.mobile,
        purpose=body.purpose,
        ip=client_ip(request, settings.trusted_proxy_hops),
    )
    await session.commit()
    if issued.otp:
        # Not a queued job: the queue keeps its arguments, and a code must never be stored.
        background.add_task(
            notifications.send_sms,
            cast(SmsSender, request.app.state.sms),
            mobile=body.mobile,
            language=body.language,
            template="otp",
            otp=issued.otp,
            minutes=str(settings.otp_ttl_seconds // 60),
        )
    return OtpSentOut(
        challenge_id=issued.challenge_id,
        expires_in_seconds=settings.otp_ttl_seconds,
        resend_after_seconds=settings.otp_resend_cooldown_seconds,
    )


@router.post("/otp/verify")
async def verify_otp(
    session: SessionDep, settings: SettingsDep, body: OtpVerifyRequest
) -> OtpVerifiedOut:
    try:
        token = await service.verify_otp(
            session, settings, challenge_id=body.challenge_id, otp=body.otp
        )
    except ApiError:
        await session.commit()
        raise
    await session.commit()
    return OtpVerifiedOut(verification_token=token)


@router.post("/signup", status_code=201)
async def sign_up(
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    body: SignupRequest,
) -> AccessTokenOut:
    created = await service.sign_up(
        session,
        settings,
        verification_token=body.verification_token,
        password=body.password.get_secret_value(),
        language=body.language,
        consent_version=body.consent_version,
    )
    await session.commit()
    return _signed_in(request, response, settings, created)


@router.post("/login")
async def log_in(
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    body: LoginRequest,
) -> AccessTokenOut:
    try:
        opened = await service.log_in(
            session,
            settings,
            mobile=body.mobile,
            password=body.password.get_secret_value(),
            ip=client_ip(request, settings.trusted_proxy_hops),
        )
    except ApiError:
        await session.commit()
        raise
    await session.commit()
    return _signed_in(request, response, settings, opened)


@router.post("/refresh")
async def refresh_session(
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> AccessTokenOut:
    if refresh_token is None:
        raise NotSignedIn
    try:
        renewed = await service.refresh(session, settings, refresh_token=refresh_token)
    except ApiError:
        await session.commit()
        raise
    await session.commit()
    return _signed_in(request, response, settings, renewed)


@router.post("/logout", status_code=204)
async def log_out(
    response: Response, session: SessionDep, refresh_token: RefreshCookie = None
) -> None:
    if refresh_token:
        await service.log_out(session, refresh_token=refresh_token)
        await session.commit()
    _forget(response)


@router.post("/password/reset", status_code=204)
async def reset_password(
    session: SessionDep, settings: SettingsDep, body: PasswordResetRequest
) -> None:
    await service.reset_password(
        session,
        settings,
        verification_token=body.verification_token,
        new_password=body.new_password.get_secret_value(),
    )
    await session.commit()
