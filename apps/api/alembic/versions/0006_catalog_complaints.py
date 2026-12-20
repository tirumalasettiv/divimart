"""Catalog search and photos, orders taken by phone, complaints, and deleted accounts.

One way once an account has been deleted: its number is gone, and the older schema needs one.
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0006_catalog_complaints"
down_revision: str | None = "0005_fulfilment"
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
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table(
        "search_alias",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("alias", sa.Text(), nullable=False),
        *_timestamps(),
        _fk("search_alias", "product_id", "product"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_search_alias")),
        sa.UniqueConstraint("product_id", "alias", name=op.f("uq_search_alias_product_id_alias")),
    )
    op.add_column("product", sa.Column("image_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_product_image_id_media_asset"),
        "product",
        "media_asset",
        ["image_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_product_image_id", "product", ["image_id"])

    op.add_column("customer_order", sa.Column("placed_by_staff_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_customer_order_placed_by_staff_id_app_user"),
        "customer_order",
        "app_user",
        ["placed_by_staff_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_customer_order_placed_by_staff_id", "customer_order", ["placed_by_staff_id"]
    )

    # A deleted account keeps its row for the order records, without the number.
    op.alter_column("app_user", "mobile_e164", existing_type=sa.Text(), nullable=True)
    op.add_column("app_user", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f("ck_app_user_deleted"),
        "app_user",
        "(deleted_at IS NULL) = (mobile_e164 IS NOT NULL)",
    )

    op.create_table(
        "complaint",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("photo_id", sa.Uuid(), nullable=True),
        sa.Column("delete_photo_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), server_default="open", nullable=False),
        sa.Column("refund_paise", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("replacement_slot_id", sa.Uuid(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("resolved_by_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "reason IN ('damaged','spoiled','wrong_item','missing','other')",
            name=op.f("ck_complaint_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('open','refunded','cash_refunded','replaced','rejected')",
            name=op.f("ck_complaint_status"),
        ),
        sa.CheckConstraint("refund_paise >= 0", name=op.f("ck_complaint_refund_paise")),
        sa.CheckConstraint(
            "(status = 'open') = (resolved_at IS NULL)", name=op.f("ck_complaint_resolved")
        ),
        _fk("complaint", "order_item_id", "order_item"),
        _fk("complaint", "user_id", "app_user"),
        _fk("complaint", "photo_id", "media_asset"),
        _fk("complaint", "replacement_slot_id", "delivery_slot"),
        _fk("complaint", "resolved_by_id", "app_user"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint")),
        sa.UniqueConstraint("order_item_id", name=op.f("uq_complaint_order_item_id")),
    )
    for column in ("user_id", "photo_id", "replacement_slot_id", "resolved_by_id"):
        op.create_index(f"ix_complaint_{column}", "complaint", [column])


def downgrade() -> None:
    op.drop_table("complaint")
    op.drop_constraint(op.f("ck_app_user_deleted"), "app_user")
    op.drop_column("app_user", "deleted_at")
    op.alter_column("app_user", "mobile_e164", existing_type=sa.Text(), nullable=False)
    op.drop_column("customer_order", "placed_by_staff_id")
    op.drop_column("product", "image_id")
    op.drop_table("search_alias")
    op.execute("DROP EXTENSION pg_trgm")
