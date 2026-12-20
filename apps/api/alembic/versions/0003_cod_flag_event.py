"""COD defaulter flag history. The app can add to it but not change or delete it."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_cod_flag_event"
down_revision: str | None = "0002_shop"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cod_flag_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("is_flagged", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("btrim(reason) <> ''", name=op.f("ck_cod_flag_event_reason")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_cod_flag_event_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.id"],
            name=op.f("fk_cod_flag_event_actor_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cod_flag_event")),
    )
    op.create_index("ix_cod_flag_event_user_id", "cod_flag_event", ["user_id"])
    op.create_index("ix_cod_flag_event_actor_id", "cod_flag_event", ["actor_id"])
    op.execute("REVOKE UPDATE, DELETE ON cod_flag_event FROM divimart_app")


def downgrade() -> None:
    op.drop_table("cod_flag_event")
