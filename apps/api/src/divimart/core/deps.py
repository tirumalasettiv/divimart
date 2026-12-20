"""What a route can ask for: a database session, the settings, and who is calling."""

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from divimart.core.config import Settings
from divimart.core.db import SessionFactory
from divimart.core.db_types import Role
from divimart.core.errors import InsufficientRole, NotSignedIn
from divimart.core.security import AccessTokens, Actor


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def _session(request: Request) -> AsyncIterator[AsyncSession]:
    sessions = cast(SessionFactory, request.app.state.sessions)
    async with sessions() as session:
        yield session


SettingsDep = Annotated[Settings, Depends(_settings)]
SessionDep = Annotated[AsyncSession, Depends(_session)]
IdempotencyKey = Annotated[UUID, Header(alias="Idempotency-Key")]

_bearer = HTTPBearer(auto_error=False)


def _actor(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor:
    if credentials is None:
        raise NotSignedIn
    return cast(AccessTokens, request.app.state.access_tokens).read(credentials.credentials)


ActorDep = Annotated[Actor, Depends(_actor)]


class AccessRule:
    """Base of the two ways a route says who may call it. A test fails on a route with neither."""

    __call__: Callable[..., Awaitable[None]]


class _RequireRoles(AccessRule):
    def __init__(self, roles: frozenset[Role]) -> None:
        self.roles = roles

    async def __call__(self, actor: ActorDep) -> None:
        if actor.role not in self.roles:
            raise InsufficientRole


class _Public(AccessRule):
    async def __call__(self) -> None:
        return None


def require_roles(*roles: Role) -> AccessRule:
    if not roles:
        raise ValueError("name at least one role, or use PUBLIC")
    return _RequireRoles(frozenset(roles))


PUBLIC = Depends(_Public())
CUSTOMER = Depends(require_roles(Role.CUSTOMER))
ADMIN = Depends(require_roles(Role.ADMIN))
