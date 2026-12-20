"""Access tokens: short-lived EdDSA JWTs that the API issues and checks itself."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from divimart.core.config import Settings
from divimart.core.db_types import Role
from divimart.core.errors import NotSignedIn

_ALGORITHM = "EdDSA"


@dataclass(frozen=True)
class Actor:
    """Who is making this request."""

    user_id: UUID
    role: Role


class AccessTokens:
    def __init__(self, settings: Settings) -> None:
        pem = settings.jwt_private_key.get_secret_value().encode("ascii")
        key = load_pem_private_key(pem, password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise TypeError("JWT_PRIVATE_KEY must be an Ed25519 key")
        self._private_key = key
        self._public_key = key.public_key()
        self._lifetime = timedelta(seconds=settings.jwt_access_ttl_seconds)

    def issue(self, actor: Actor, *, session_id: UUID) -> str:
        now = datetime.now(UTC)
        claims = {
            "sub": str(actor.user_id),
            "role": actor.role.value,
            "sid": str(session_id),
            "iat": now,
            "exp": now + self._lifetime,
        }
        return jwt.encode(claims, self._private_key, algorithm=_ALGORITHM)

    def read(self, token: str) -> Actor:
        try:
            claims = jwt.decode(
                token,
                self._public_key,
                algorithms=[_ALGORITHM],
                options={"require": ["exp", "sub", "role"]},
            )
            return Actor(user_id=UUID(claims["sub"]), role=Role(claims["role"]))
        except (jwt.InvalidTokenError, ValueError) as exc:
            raise NotSignedIn from exc
