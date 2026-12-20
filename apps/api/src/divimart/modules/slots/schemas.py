from datetime import date, datetime

from pydantic import BaseModel


class SlotOut(BaseModel):
    cutoff_at: datetime
    delivery_date: date
    is_open: bool
