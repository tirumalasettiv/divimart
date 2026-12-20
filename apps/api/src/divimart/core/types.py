"""Field types shared by request models, so each rule about a value is written once."""

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

type Language = Literal["en", "te"]
# What a customer wants when an item runs out.
type SubstitutionPref = Literal["replace_similar", "refund"]

Paise = Annotated[int, Field(ge=0)]
Pincode = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{5}$")]


def _to_e164(value: str) -> str:
    digits = re.sub(r"[\s-]", "", value).removeprefix("+91")
    if not re.fullmatch(r"[6-9][0-9]{9}", digits):
        raise ValueError("not an Indian mobile number")
    return f"+91{digits}"


MobileNumber = Annotated[str, AfterValidator(_to_e164)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None
