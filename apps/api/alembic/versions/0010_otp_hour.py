"""How many codes went out per hour, to notice when somebody abuses them."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0010_otp_hour"
down_revision: str | None = "0009_manifest_photos"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column[Any]]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.create_table(
        "otp_hour",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("hour_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_count", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("sent_count > 0", name=op.f("ck_otp_hour_sent_count")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_otp_hour")),
        sa.UniqueConstraint("hour_at", name=op.f("uq_otp_hour_hour_at")),
    )


def downgrade() -> None:
    op.drop_table("otp_hour")
