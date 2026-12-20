"""Photos of the signed paper sheets. Going back fails while there are any."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0009_manifest_photos"
down_revision: str | None = "0008_substitutes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column[Any]]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column],
        [f"{target}.id"],
        name=op.f(f"fk_{table}_{column}_{target}"),
        ondelete="RESTRICT",
    )


_OLD_KINDS = "kind IN ('product','signature','delivery_photo','complaint_photo')"
_NEW_KINDS = "kind IN ('product','signature','delivery_photo','complaint_photo','manifest_photo')"


def _allow(kinds: str) -> None:
    op.drop_constraint(op.f("ck_media_asset_kind"), "media_asset")
    op.create_check_constraint(op.f("ck_media_asset_kind"), "media_asset", kinds)


def upgrade() -> None:
    _allow(_NEW_KINDS)
    op.create_table(
        "manifest_photo",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("photo_id", sa.Uuid(), nullable=False),
        sa.Column("delete_after", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        _fk("manifest_photo", "batch_id", "delivery_batch"),
        _fk("manifest_photo", "photo_id", "media_asset"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_manifest_photo")),
        sa.UniqueConstraint("photo_id", name=op.f("uq_manifest_photo_photo_id")),
    )
    op.create_index("ix_manifest_photo_batch_id", "manifest_photo", ["batch_id"])
    op.create_index("ix_manifest_photo_delete_after", "manifest_photo", ["delete_after"])


def downgrade() -> None:
    op.drop_table("manifest_photo")
    _allow(_OLD_KINDS)
