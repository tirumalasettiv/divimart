from uuid import UUID

from pydantic import BaseModel

from divimart.core.types import MobileNumber, ORMModel, Pincode


class ServiceAreaOut(ORMModel):
    id: UUID
    pincode: str
    village_en: str
    village_te: str
    town: str


class ServedOut(BaseModel):
    areas: list[ServiceAreaOut]


class WaitlistIn(BaseModel):
    mobile: MobileNumber
    pincode: Pincode
