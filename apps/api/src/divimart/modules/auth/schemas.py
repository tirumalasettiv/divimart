from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from divimart.core.types import Language, MobileNumber
from divimart.modules.auth.domain import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH

type OtpPurpose = Literal["signup", "reset"]

_Otp = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
_NewPassword = Annotated[
    SecretStr, Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
]


class OtpRequest(BaseModel):
    mobile: MobileNumber
    purpose: OtpPurpose
    language: Language = "en"


class OtpSentOut(BaseModel):
    challenge_id: UUID
    expires_in_seconds: int
    resend_after_seconds: int


class OtpVerifyRequest(BaseModel):
    challenge_id: UUID
    otp: _Otp


class OtpVerifiedOut(BaseModel):
    verification_token: str


class SignupRequest(BaseModel):
    verification_token: str
    password: _NewPassword
    language: Language
    # The consent text the customer saw, so a later change of wording can be told apart.
    consent_version: Annotated[str, StringConstraints(min_length=1, max_length=40)]


class LoginRequest(BaseModel):
    mobile: MobileNumber
    password: Annotated[SecretStr, Field(max_length=MAX_PASSWORD_LENGTH)]


class PasswordResetRequest(BaseModel):
    verification_token: str
    new_password: _NewPassword


class AccessTokenOut(BaseModel):
    access_token: str
    expires_in_seconds: int
