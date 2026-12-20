"""Sign-up, sign-in and sessions.

Wrong codes and wrong passwords must be counted even though the request fails, so the router commits
before it passes those errors on.
"""

import asyncio
import hmac
import secrets
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import cast
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from divimart.core import audit
from divimart.core.config import Settings
from divimart.core.db_types import Role
from divimart.core.errors import NotFound, NotSignedIn
from divimart.core.security import Actor
from divimart.core.time import utc_now
from divimart.core.types import Language
from divimart.modules.auth import domain
from divimart.modules.auth.errors import (
    AlreadyRegistered,
    LoginFailed,
    LoginLocked,
    OtpExpired,
    OtpInvalid,
    OtpRateLimited,
    VerificationExpired,
    WeakPassword,
    WrongPassword,
)
from divimart.modules.auth.models import AppUser, LoginAttempt, OtpChallenge, RefreshToken
from divimart.modules.auth.schemas import OtpPurpose
from divimart.modules.customers import service as customers
from divimart.modules.notifications import service as notifications

_MAX_OTPS_PER_HOUR_PER_MOBILE = 5
_MAX_FAILED_LOGINS_PER_IP = 30
_VERIFICATION_LIFETIME = timedelta(minutes=10)
_ATTEMPTS_KEPT_FOR = timedelta(days=1)
# Two tabs, or a retry after a lost reply, may send the same refresh token at almost the same time.
_REUSE_GRACE = timedelta(seconds=10)

_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=1)
# Checked when the number is unknown, so a wrong number takes as long as a wrong password.
_UNKNOWN_USER_HASH = _hasher.hash(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class Contact:
    mobile: str
    language: Language


@dataclass(frozen=True)
class IssuedOtp:
    challenge_id: UUID
    otp: str | None
    """None when no SMS should go out. The reply is the same, or it would reveal who signed up."""


@dataclass(frozen=True)
class Session:
    actor: Actor
    family_id: UUID
    refresh_token: str


async def request_otp(
    session: AsyncSession, settings: Settings, *, mobile: str, purpose: OtpPurpose, ip: str
) -> IssuedOtp:
    # One request at a time per number, so parallel requests cannot slip under the limits.
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(mobile, 0))))
    now = utc_now()
    cooldown = timedelta(seconds=settings.otp_resend_cooldown_seconds)
    last_sent_at = await session.scalar(
        select(func.max(OtpChallenge.created_at)).where(OtpChallenge.mobile_e164 == mobile)
    )
    if last_sent_at and now - last_sent_at < cooldown:
        wait = int((last_sent_at + cooldown - now).total_seconds()) + 1
        raise OtpRateLimited(extra={"retry_after_seconds": wait})
    for mine, limit in (
        (OtpChallenge.mobile_e164 == mobile, _MAX_OTPS_PER_HOUR_PER_MOBILE),
        (OtpChallenge.requester_ip == ip, settings.otp_max_per_hour_per_ip),
    ):
        sent = await session.scalar(
            select(func.count())
            .select_from(OtpChallenge)
            .where(mine, OtpChallenge.created_at > now - timedelta(hours=1))
        )
        if (sent or 0) >= limit:
            raise OtpRateLimited(extra={"retry_after_seconds": 3600})

    challenge_id, otp = uuid7(), domain.new_otp()
    session.add(
        OtpChallenge(
            id=challenge_id,
            mobile_e164=mobile,
            purpose=purpose,
            otp_hash=domain.hash_otp(settings.otp_pepper.get_secret_value(), challenge_id, otp),
            expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
            requester_ip=ip,
        )
    )
    registered = await _find_user(session, mobile) is not None
    wanted = registered if purpose == "reset" else not registered
    if wanted:
        await notifications.count_otp(session, now)
    return IssuedOtp(challenge_id, otp if wanted else None)


async def verify_otp(
    session: AsyncSession, settings: Settings, *, challenge_id: UUID, otp: str
) -> str:
    """Returns a token that proves the number, good for one sign-up or one password reset."""
    challenge = await session.scalar(
        select(OtpChallenge).where(OtpChallenge.id == challenge_id).with_for_update()
    )
    now = utc_now()
    if (
        challenge is None
        or challenge.consumed_at
        or challenge.expires_at <= now
        or challenge.attempts >= settings.otp_max_attempts
    ):
        raise OtpExpired
    expected = domain.hash_otp(settings.otp_pepper.get_secret_value(), challenge.id, otp)
    if not hmac.compare_digest(expected, challenge.otp_hash):
        challenge.attempts += 1
        left = settings.otp_max_attempts - challenge.attempts
        raise OtpInvalid(extra={"attempts_left": left})
    challenge.consumed_at = now
    claims = {
        "jti": str(challenge.id),
        "mobile": challenge.mobile_e164,
        "purpose": challenge.purpose,
        "exp": now + _VERIFICATION_LIFETIME,
    }
    return jwt.encode(
        claims, settings.verification_token_secret.get_secret_value(), algorithm="HS256"
    )


async def sign_up(
    session: AsyncSession,
    settings: Settings,
    *,
    verification_token: str,
    password: str,
    language: Language,
    consent_version: str,
) -> Session:
    mobile = await _redeem(session, settings, verification_token, purpose="signup")
    if await _find_user(session, mobile):
        raise AlreadyRegistered
    user = AppUser(
        mobile_e164=mobile,
        password_hash=await _hash_password(password, mobile),
        role=Role.CUSTOMER,
        mobile_verified_at=utc_now(),
        language=language,
    )
    session.add(user)
    await session.flush()
    customers.create_profile(session, user_id=user.id, consent_version=consent_version)
    return _start_session(session, settings, user, family_id=uuid7())


async def log_in(
    session: AsyncSession, settings: Settings, *, mobile: str, password: str, ip: str
) -> Session:
    since = utc_now() - timedelta(minutes=settings.login_lockout_minutes)
    recent_failures = (
        select(func.count())
        .select_from(LoginAttempt)
        .where(~LoginAttempt.succeeded, LoginAttempt.created_at > since)
    )
    last_success = (
        select(func.max(LoginAttempt.created_at))
        .where(LoginAttempt.mobile_e164 == mobile, LoginAttempt.succeeded)
        .scalar_subquery()
    )
    failures = await session.scalar(
        recent_failures.where(
            LoginAttempt.mobile_e164 == mobile,
            LoginAttempt.created_at > func.coalesce(last_success, since),
        )
    )
    failures_from_ip = await session.scalar(recent_failures.where(LoginAttempt.ip == ip))
    if (failures or 0) >= settings.login_max_failures or (
        failures_from_ip or 0
    ) >= _MAX_FAILED_LOGINS_PER_IP:
        raise LoginLocked

    user = await _find_user(session, mobile)
    right = await _matches(user.password_hash if user else _UNKNOWN_USER_HASH, password)
    session.add(LoginAttempt(mobile_e164=mobile, succeeded=bool(user and right), ip=ip))
    if user is None or not right:
        if user and (failures or 0) + 1 == settings.login_max_failures:
            audit.record(
                session, actor=None, action="user.login_locked", entity="user", entity_id=user.id
            )
        raise LoginFailed
    return _start_session(session, settings, user, family_id=uuid7())


async def refresh(session: AsyncSession, settings: Settings, *, refresh_token: str) -> Session:
    """Swaps a refresh token for a new one. An old one turning up again means it was copied, so the
    whole sign-in it belongs to is ended.
    """
    now = utc_now()
    token = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == domain.hash_token(refresh_token))
        .with_for_update()
    )
    if token is None or token.revoked_at or token.expires_at <= now:
        raise NotSignedIn
    if token.rotated_at and now - token.rotated_at > _REUSE_GRACE:
        await _revoke(session, RefreshToken.family_id == token.family_id)
        audit.record(
            session,
            actor=None,
            action="user.refresh_token_reused",
            entity="user",
            entity_id=token.user_id,
        )
        raise NotSignedIn
    token.rotated_at = token.rotated_at or now
    user = (await session.scalars(select(AppUser).where(AppUser.id == token.user_id))).one()
    return _start_session(session, settings, user, family_id=token.family_id)


async def log_out(session: AsyncSession, *, refresh_token: str) -> None:
    family_id = await session.scalar(
        select(RefreshToken.family_id).where(
            RefreshToken.token_hash == domain.hash_token(refresh_token)
        )
    )
    if family_id:
        await _revoke(session, RefreshToken.family_id == family_id)


async def reset_password(
    session: AsyncSession, settings: Settings, *, verification_token: str, new_password: str
) -> None:
    mobile = await _redeem(session, settings, verification_token, purpose="reset")
    user = await _find_user(session, mobile)
    if user is None:
        raise VerificationExpired
    user.password_hash = await _hash_password(new_password, mobile)
    await _revoke(session, RefreshToken.user_id == user.id)
    # Counts as a success, so a customer locked out by wrong passwords can log in again.
    session.add(LoginAttempt(mobile_e164=mobile, succeeded=True, ip="0.0.0.0"))  # noqa: S104
    audit.record(
        session, actor=None, action="user.password_reset", entity="user", entity_id=user.id
    )


async def delete_old_attempts(session: AsyncSession) -> None:
    """Codes and login attempts hold phone numbers and are useless after the longest limit."""
    for table in (OtpChallenge, LoginAttempt):
        await session.execute(
            delete(table).where(table.created_at < utc_now() - _ATTEMPTS_KEPT_FOR)
        )


async def get_contact(session: AsyncSession, user_id: UUID) -> Contact:
    user = await session.get(AppUser, user_id)
    if user is None:
        raise NotFound
    return Contact(mobile=user.mobile_e164 or "", language=cast(Language, user.language))


async def mobiles_of(session: AsyncSession, user_ids: Collection[UUID]) -> dict[UUID, str]:
    rows = await session.execute(
        select(AppUser.id, AppUser.mobile_e164).where(AppUser.id.in_(user_ids))
    )
    return {user_id: mobile or "" for user_id, mobile in rows}


async def find_by_last4(session: AsyncSession, last4: str) -> Sequence[UUID]:
    """Accounts whose number ends in the four digits a masked number shows."""
    return (
        await session.scalars(select(AppUser.id).where(func.right(AppUser.mobile_e164, 4) == last4))
    ).all()


@dataclass(frozen=True)
class Rider:
    user_id: UUID
    name: str | None
    mobile: str


async def list_riders(session: AsyncSession) -> Sequence[Rider]:
    riders = await session.scalars(
        select(AppUser).where(AppUser.role == Role.DELIVERY).order_by(AppUser.staff_name)
    )
    return [Rider(user.id, user.staff_name, user.mobile_e164 or "") for user in riders]


async def find_rider(session: AsyncSession, user_id: UUID) -> Rider:
    user = await session.get(AppUser, user_id)
    if user is None or user.role is not Role.DELIVERY:
        raise NotFound
    return Rider(user.id, user.staff_name, user.mobile_e164 or "")


async def staff_names(
    session: AsyncSession, user_ids: Collection[UUID | None]
) -> dict[UUID, str | None]:
    rows = await session.execute(
        select(AppUser.id, AppUser.staff_name).where(AppUser.id.in_(user_ids))
    )
    return {user_id: name for user_id, name in rows}


async def set_language(session: AsyncSession, user_id: UUID, language: Language) -> None:
    await session.execute(update(AppUser).where(AppUser.id == user_id).values(language=language))


async def hold_account(session: AsyncSession, user_id: UUID) -> None:
    found = await session.scalar(
        select(AppUser.id)
        .where(AppUser.id == user_id, AppUser.deleted_at.is_(None))
        .with_for_update(read=True, key_share=True)
    )
    if found is None:
        raise NotSignedIn


async def delete_account(session: AsyncSession, *, actor: Actor, password: str) -> str:
    """Ends every sign-in and forgets the number, which can then sign up afresh. Returns the number,
    for the other modules to forget it too.
    """
    user = await session.get_one(AppUser, actor.user_id, with_for_update=True)
    if user.mobile_e164 is None:
        raise NotSignedIn
    if not await _matches(user.password_hash, password):
        raise WrongPassword
    await _revoke(session, RefreshToken.user_id == user.id)
    audit.record(session, actor=actor, action="user.deleted", entity="user", entity_id=user.id)
    mobile = user.mobile_e164
    for table in (OtpChallenge, LoginAttempt):
        await session.execute(delete(table).where(table.mobile_e164 == mobile))
    user.mobile_e164, user.password_hash, user.deleted_at = None, "", utc_now()
    return mobile


async def set_role(
    session: AsyncSession, *, mobile: str, role: Role, staff_name: str | None = None
) -> None:
    """Takes effect when the account next logs in or renews its access token."""
    user = await _find_user(session, mobile)
    if user is None:
        raise NotFound
    audit.record(
        session,
        actor=None,
        action="user.role_changed",
        entity="user",
        entity_id=user.id,
        before={"role": user.role.value},
        after={"role": role.value},
    )
    user.role = role
    if staff_name:
        user.staff_name = staff_name


async def _find_user(session: AsyncSession, mobile: str) -> AppUser | None:
    return await session.scalar(select(AppUser).where(AppUser.mobile_e164 == mobile))


async def _redeem(
    session: AsyncSession, settings: Settings, token: str, *, purpose: OtpPurpose
) -> str:
    try:
        claims = jwt.decode(
            token,
            settings.verification_token_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "jti"]},
        )
    except jwt.InvalidTokenError as exc:
        raise VerificationExpired from exc
    if claims["purpose"] != purpose:
        raise VerificationExpired
    redeemed: str | None = await session.scalar(
        update(OtpChallenge)
        .where(OtpChallenge.id == UUID(claims["jti"]), OtpChallenge.redeemed_at.is_(None))
        .values(redeemed_at=utc_now())
        .returning(OtpChallenge.mobile_e164)
    )
    if redeemed is None:
        raise VerificationExpired
    return redeemed


def _start_session(
    session: AsyncSession, settings: Settings, user: AppUser, *, family_id: UUID
) -> Session:
    refresh_token = secrets.token_urlsafe(32)
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=domain.hash_token(refresh_token),
            expires_at=utc_now() + timedelta(days=settings.refresh_token_ttl_days),
        )
    )
    return Session(Actor(user_id=user.id, role=user.role), family_id, refresh_token)


async def _revoke(session: AsyncSession, which: object) -> None:
    await session.execute(
        update(RefreshToken)
        .where(which, RefreshToken.revoked_at.is_(None))  # type: ignore[arg-type]
        .values(revoked_at=utc_now())
    )


async def _hash_password(password: str, mobile: str) -> str:
    if domain.is_weak_password(password, mobile):
        raise WeakPassword
    return await asyncio.to_thread(_hasher.hash, password)


async def _matches(password_hash: str, password: str) -> bool:
    try:
        return await asyncio.to_thread(_hasher.verify, password_hash, password)
    except VerifyMismatchError:
        return False
