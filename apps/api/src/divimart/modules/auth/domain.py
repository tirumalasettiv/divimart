"""Pure rules for codes and passwords."""

import hashlib
import hmac
import secrets
from pathlib import Path
from uuid import UUID

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# The top 100,000 of a public breach that are long enough to be accepted here, in lower case.
# From SecLists (MIT licence, in the file next to it).
_BREACHED_PASSWORDS = frozenset(
    Path(__file__).with_name("breached_passwords.txt").read_text("ascii").split()
)
# Easy to guess here, and not in that list.
_LOCAL_PASSWORDS = frozenset(
    {"india123", "krishna123", "saibaba123", "divimart", "divimart123", "welcome123", "admin123"}
)


def is_weak_password(password: str, mobile: str) -> bool:
    lowered = password.lower()
    return (
        lowered in _BREACHED_PASSWORDS
        or lowered in _LOCAL_PASSWORDS
        or lowered in mobile
        or len(set(lowered)) < 3
    )


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(pepper: str, challenge_id: UUID, otp: str) -> str:
    return hmac.new(pepper.encode(), f"{challenge_id}{otp}".encode(), hashlib.sha256).hexdigest()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
