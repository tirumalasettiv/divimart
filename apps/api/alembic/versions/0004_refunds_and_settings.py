"""Refunds, text messages sent once per event, and the settings an admin can change."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_refunds_and_settings"
down_revision: str | None = "0003_cod_flag_event"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_STATUSES = "'created','captured','failed','cod_pending','cod_collected','cod_failed'"


def _timestamps() -> list[sa.Column[Any]]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.drop_constraint(op.f("ck_payment_status"), "payment")
    op.create_check_constraint(
        op.f("ck_payment_status"), "payment", f"status IN ({_OLD_STATUSES},'cod_voided')"
    )
    # Nobody collects cash for an order that was never placed.
    op.execute(
        "UPDATE payment SET status = 'cod_voided' FROM customer_order o "
        "WHERE o.id = payment.order_id AND payment.status = 'cod_pending' "
        "AND o.status IN ('payment_expired','cancelled')"
    )
    op.create_table(
        "refund",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="requested", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="1", nullable=False),
        sa.Column("razorpay_refund_id", sa.Text(), nullable=True),
        sa.Column("requested_by_id", sa.Uuid(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("amount_paise > 0", name=op.f("ck_refund_amount_paise")),
        sa.CheckConstraint(
            "reason IN ('short_item','door_rejection','complaint','cancellation',"
            "'failed_delivery','late_payment','goodwill')",
            name=op.f("ck_refund_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('requested','processing','processed','failed')",
            name=op.f("ck_refund_status"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payment.id"],
            name=op.f("fk_refund_payment_id_payment"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_id"],
            ["app_user.id"],
            name=op.f("fk_refund_requested_by_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refund")),
        sa.UniqueConstraint("razorpay_refund_id", name=op.f("uq_refund_razorpay_refund_id")),
    )
    op.create_index("ix_refund_payment_id", "refund", ["payment_id"])
    op.create_index("ix_refund_requested_by_id", "refund", ["requested_by_id"])
    op.create_table(
        "notification",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dedupe_key", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("template", sa.Text(), nullable=False),
        sa.Column("values", postgresql.JSONB(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_notification_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_notification_dedupe_key")),
    )
    op.create_index("ix_notification_user_id", "notification", ["user_id"])
    op.create_table(
        "app_setting",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("delivery_fee_free_from_paise", sa.BigInteger(), nullable=False),
        sa.Column("delivery_fee_percent", sa.Integer(), nullable=False),
        sa.Column("is_online_checkout_on", sa.Boolean(), nullable=False),
        sa.Column("is_telugu_on", sa.Boolean(), nullable=False),
        sa.Column("proof_retention_months", sa.Integer(), nullable=False),
        sa.Column("location_mismatch_metres", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "delivery_fee_free_from_paise >= 0 AND delivery_fee_percent BETWEEN 0 AND 100",
            name=op.f("ck_app_setting_delivery_fee"),
        ),
        sa.CheckConstraint(
            "proof_retention_months BETWEEN 1 AND 120", name=op.f("ck_app_setting_retention")
        ),
        sa.CheckConstraint(
            "location_mismatch_metres > 0", name=op.f("ck_app_setting_location_mismatch")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_setting")),
    )
    op.create_index("uq_app_setting_one_row", "app_setting", [sa.text("(true)")], unique=True)
    op.execute(
        "INSERT INTO app_setting (id, delivery_fee_free_from_paise, delivery_fee_percent, "
        "is_online_checkout_on, is_telugu_on, proof_retention_months, location_mismatch_metres) "
        "VALUES (uuidv7(), 30000, 10, true, true, 12, 200)"
    )


def downgrade() -> None:
    op.drop_table("app_setting")
    op.drop_table("notification")
    op.drop_table("refund")
    op.execute("UPDATE payment SET status = 'cod_pending' WHERE status = 'cod_voided'")
    op.drop_constraint(op.f("ck_payment_status"), "payment")
    op.create_check_constraint(op.f("ck_payment_status"), "payment", f"status IN ({_OLD_STATUSES})")
