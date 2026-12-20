from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from divimart.core.types import Language, MobileNumber, SubstitutionPref
from divimart.modules.zones.schemas import ServiceAreaOut

_Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
_Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
_Landmark = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class MeOut(BaseModel):
    id: UUID
    mobile: str
    language: Language
    substitution_default: SubstitutionPref


class MeUpdate(BaseModel):
    """Only what is sent changes."""

    language: Language | None = None
    substitution_default: SubstitutionPref | None = None


class DeleteAccountIn(BaseModel):
    password: Annotated[SecretStr, Field(max_length=128)]


class AddressIn(BaseModel):
    service_area_id: UUID
    recipient_name: _Name
    recipient_mobile: MobileNumber
    line1: _Line
    landmark: _Landmark | None = None


class AddressOut(BaseModel):
    id: UUID
    recipient_name: str
    recipient_mobile: str
    line1: str
    landmark: str | None
    area: ServiceAreaOut
    is_default: bool
