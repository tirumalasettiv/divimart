"""What an admin can change while the shop runs. One row; everything else is a `Settings` value."""

from sqlalchemy import BigInteger, CheckConstraint, Index, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class AppSetting(UUIDPk, Timestamps, Base):
    __tablename__ = "app_setting"
    __table_args__ = (
        Index("uq_app_setting_one_row", text("(true)"), unique=True),
        CheckConstraint(
            "delivery_fee_free_from_paise >= 0 AND delivery_fee_percent BETWEEN 0 AND 100",
            name="delivery_fee",
        ),
        CheckConstraint("proof_retention_months BETWEEN 1 AND 120", name="retention"),
        CheckConstraint("location_mismatch_metres > 0", name="location_mismatch"),
    )

    delivery_fee_free_from_paise: Mapped[int] = mapped_column(BigInteger)
    delivery_fee_percent: Mapped[int]
    is_online_checkout_on: Mapped[bool]
    is_telugu_on: Mapped[bool]
    proof_retention_months: Mapped[int]
    location_mismatch_metres: Mapped[int]


async def load(session: AsyncSession, *, for_update: bool = False) -> AppSetting:
    query = select(AppSetting).execution_options(populate_existing=True)
    return (await session.scalars(query.with_for_update() if for_update else query)).one()
