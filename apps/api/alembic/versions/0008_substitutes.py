"""What a customer wants when an item runs out, and what was sent instead."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_substitutes"
down_revision: str | None = "0007_audit_request"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "customer_profile",
        sa.Column("substitution_default", sa.Text(), server_default="refund", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_customer_profile_substitution_default"),
        "customer_profile",
        "substitution_default IN ('replace_similar','refund')",
    )
    op.add_column(
        "order_item",
        sa.Column("substitution_pref", sa.Text(), server_default="refund", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_order_item_substitution_pref"),
        "order_item",
        "substitution_pref IN ('replace_similar','refund')",
    )
    op.add_column("order_item", sa.Column("substitute_for_item_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_order_item_substitute_for_item_id_order_item"),
        "order_item",
        "order_item",
        ["substitute_for_item_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_order_item_substitute_for_item_id", "order_item", ["substitute_for_item_id"]
    )


def downgrade() -> None:
    op.drop_column("order_item", "substitute_for_item_id")
    op.drop_column("order_item", "substitution_pref")
    op.drop_column("customer_profile", "substitution_default")
