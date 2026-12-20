from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk
from divimart.core.db_types import Role, RoleType


class AppUser(UUIDPk, Timestamps, Base):
    __tablename__ = "app_user"
    __table_args__ = (
        CheckConstraint(r"mobile_e164 ~ '^\+91[6-9][0-9]{9}$'", name="mobile_e164"),
        CheckConstraint("language IN ('en','te')", name="language"),
        CheckConstraint("(deleted_at IS NULL) = (mobile_e164 IS NOT NULL)", name="deleted"),
    )

    # Empty only once the account is deleted.
    mobile_e164: Mapped[str | None] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[Role] = mapped_column(RoleType, server_default="customer")
    mobile_verified_at: Mapped[datetime]
    language: Mapped[str] = mapped_column(Text, server_default="en")
    # Riders and admins only. Customers are known by the name on their address.
    staff_name: Mapped[str | None] = mapped_column(Text)
    deleted_at: Mapped[datetime | None]


class OtpChallenge(UUIDPk, Timestamps, Base):
    __tablename__ = "otp_challenge"
    __table_args__ = (
        CheckConstraint("purpose IN ('signup','reset')", name="purpose"),
        Index("ix_otp_challenge_mobile_e164_created_at", "mobile_e164", "created_at"),
        Index("ix_otp_challenge_requester_ip_created_at", "requester_ip", "created_at"),
    )

    mobile_e164: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(Text)
    otp_hash: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(server_default="0")
    consumed_at: Mapped[datetime | None]
    # When the token given for a correct code was spent, so it works only once.
    redeemed_at: Mapped[datetime | None]
    requester_ip: Mapped[str] = mapped_column(INET)


class LoginAttempt(UUIDPk, Timestamps, Base):
    __tablename__ = "login_attempt"
    __table_args__ = (
        Index("ix_login_attempt_mobile_e164_created_at", "mobile_e164", "created_at"),
        Index("ix_login_attempt_ip_created_at", "ip", "created_at"),
    )

    mobile_e164: Mapped[str] = mapped_column(Text)
    succeeded: Mapped[bool]
    ip: Mapped[str] = mapped_column(INET)


class RefreshToken(UUIDPk, Timestamps, Base):
    __tablename__ = "refresh_token"
    __table_args__ = (
        Index("ix_refresh_token_user_id", "user_id"),
        Index("ix_refresh_token_family_id", "family_id"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    family_id: Mapped[UUID]
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[datetime]
    rotated_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
