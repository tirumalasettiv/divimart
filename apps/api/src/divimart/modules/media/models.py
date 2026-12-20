from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from divimart.core.db import Base, Timestamps, UUIDPk


class MediaAsset(UUIDPk, Timestamps, Base):
    """A picture in storage. Its id is chosen by the phone, so sending it again changes nothing."""

    __tablename__ = "media_asset"
    __table_args__ = (
        Index("ix_media_asset_uploader_id", "uploader_id"),
        CheckConstraint(
            "kind IN ('product','signature','delivery_photo','complaint_photo','manifest_photo')",
            name="kind",
        ),
    )

    kind: Mapped[str] = mapped_column(Text)
    uploader_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    # Of the file as it was sent, to notice the same photo used twice.
    sha256: Mapped[str] = mapped_column(Text)
    width: Mapped[int]
    height: Mapped[int]
