"""The basket a customer wants every week."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0011_standing_orders"
down_revision: str | None = "0010_otp_hour"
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


def upgrade() -> None:
    op.create_table(
        "standing_order",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("address_id", sa.Uuid(), nullable=False),
        sa.Column("pay_all_online", sa.Boolean(), nullable=False),
        sa.Column("last_slot_id", sa.Uuid(), nullable=True),
        sa.Column("last_result", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "last_result IN ('placed','skipped','failed')",
            name=op.f("ck_standing_order_last_result"),
        ),
        sa.CheckConstraint(
            "(last_slot_id IS NULL) = (last_result IS NULL)", name=op.f("ck_standing_order_last")
        ),
        _fk("standing_order", "user_id", "app_user"),
        _fk("standing_order", "address_id", "address"),
        _fk("standing_order", "last_slot_id", "delivery_slot"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_standing_order")),
        sa.UniqueConstraint("user_id", name=op.f("uq_standing_order_user_id")),
    )
    op.create_index("ix_standing_order_address_id", "standing_order", ["address_id"])
    op.create_index("ix_standing_order_last_slot_id", "standing_order", ["last_slot_id"])
    op.create_table(
        "standing_order_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("standing_order_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("qty BETWEEN 1 AND 20", name=op.f("ck_standing_order_item_qty")),
        _fk("standing_order_item", "standing_order_id", "standing_order"),
        _fk("standing_order_item", "variant_id", "product_variant"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_standing_order_item")),
        sa.UniqueConstraint(
            "standing_order_id",
            "variant_id",
            name=op.f("uq_standing_order_item_standing_order_id_variant_id"),
        ),
    )
    op.create_index("ix_standing_order_item_variant_id", "standing_order_item", ["variant_id"])


def downgrade() -> None:
    op.drop_table("standing_order_item")
    op.drop_table("standing_order")
