from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class ServiceArea(UUIDPk, Timestamps, Base):
    __tablename__ = "service_area"
    __table_args__ = (
        UniqueConstraint("pincode", "village_en"),
        CheckConstraint(
            "town IN ('Avanigadda','Nizampatnam','Repalle','Nagayalanka')", name="town"
        ),
    )

    pincode: Mapped[str] = mapped_column(Text)
    village_en: Mapped[str] = mapped_column(Text)
    village_te: Mapped[str] = mapped_column(Text)
    town: Mapped[str] = mapped_column(Text)
    route_code: Mapped[str] = mapped_column(Text)
    # The middle of the village, to notice a delivery photo taken far away. Empty until known.
    geo_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    geo_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    active: Mapped[bool] = mapped_column(server_default="true")


class ServiceWaitlist(UUIDPk, Timestamps, Base):
    __tablename__ = "service_waitlist"
    __table_args__ = (
        UniqueConstraint("mobile_e164", "pincode"),
        Index("ix_service_waitlist_pincode", "pincode"),
    )

    mobile_e164: Mapped[str] = mapped_column(Text)
    pincode: Mapped[str] = mapped_column(Text)
