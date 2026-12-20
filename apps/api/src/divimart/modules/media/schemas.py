from uuid import UUID

from pydantic import BaseModel


class MediaOut(BaseModel):
    id: UUID
    width: int
    height: int
