"""Packing, delivery batches, proof of delivery, cash handover, and the pictures they need."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0005_fulfilment"
down_revision: str | None = "0004_refunds_and_settings"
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
    op.add_column("app_user", sa.Column("staff_name", sa.Text(), nullable=True))
    op.add_column("service_area", sa.Column("geo_lat", sa.Numeric(9, 6), nullable=True))
    op.add_column("service_area", sa.Column("geo_lng", sa.Numeric(9, 6), nullable=True))
    op.add_column("order_item", sa.Column("packed_qty", sa.Integer(), nullable=True))
    op.add_column("order_item", sa.Column("accepted_qty", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_order_item_packed_qty"), "order_item", "packed_qty BETWEEN 0 AND ordered_qty"
    )
    op.create_check_constraint(
        op.f("ck_order_item_accepted_qty"), "order_item", "accepted_qty BETWEEN 0 AND packed_qty"
    )

    op.create_table(
        "media_asset",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("uploader_id", sa.Uuid(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "kind IN ('product','signature','delivery_photo','complaint_photo')",
            name=op.f("ck_media_asset_kind"),
        ),
        _fk("media_asset", "uploader_id", "app_user"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_asset")),
    )
    op.create_index("ix_media_asset_uploader_id", "media_asset", ["uploader_id"])

    op.create_table(
        "delivery_batch",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slot_id", sa.Uuid(), nullable=False),
        sa.Column("route_code", sa.Text(), nullable=False),
        sa.Column("rider_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), server_default="planned", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('planned','out','reconciled')", name=op.f("ck_delivery_batch_status")
        ),
        sa.CheckConstraint(
            "status = 'planned' OR rider_id IS NOT NULL", name=op.f("ck_delivery_batch_rider")
        ),
        _fk("delivery_batch", "slot_id", "delivery_slot"),
        _fk("delivery_batch", "rider_id", "app_user"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_delivery_batch")),
        sa.UniqueConstraint(
            "slot_id", "route_code", name=op.f("uq_delivery_batch_slot_id_route_code")
        ),
    )
    op.create_index("ix_delivery_batch_rider_id", "delivery_batch", ["rider_id"])

    op.create_table(
        "delivery_stop",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("cod_due_paise", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("cod_collected_paise", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("cod_mode", sa.Text(), nullable=True),
        sa.Column("cod_short_reason", sa.Text(), nullable=True),
        sa.Column("has_conflict", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("recorded_by_id", sa.Uuid(), nullable=True),
        sa.Column("client_recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('pending','delivered','partially_delivered','failed')",
            name=op.f("ck_delivery_stop_status"),
        ),
        sa.CheckConstraint(
            "status <> 'failed' OR failure_reason IS NOT NULL",
            name=op.f("ck_delivery_stop_failure_reason"),
        ),
        sa.CheckConstraint(
            "cod_due_paise >= 0 AND cod_collected_paise BETWEEN 0 AND cod_due_paise",
            name=op.f("ck_delivery_stop_cod"),
        ),
        sa.CheckConstraint("cod_mode IN ('cash','upi')", name=op.f("ck_delivery_stop_cod_mode")),
        _fk("delivery_stop", "batch_id", "delivery_batch"),
        _fk("delivery_stop", "order_id", "customer_order"),
        _fk("delivery_stop", "recorded_by_id", "app_user"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_delivery_stop")),
        sa.UniqueConstraint("order_id", name=op.f("uq_delivery_stop_order_id")),
        # Checked at commit, so stops can be put in a new order.
        sa.UniqueConstraint(
            "batch_id",
            "sequence",
            name=op.f("uq_delivery_stop_batch_id_sequence"),
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    op.create_index("ix_delivery_stop_recorded_by_id", "delivery_stop", ["recorded_by_id"])

    op.create_table(
        "proof_of_delivery",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("stop_id", sa.Uuid(), nullable=False),
        sa.Column("signer_name", sa.Text(), nullable=True),
        sa.Column("is_on_paper", sa.Boolean(), nullable=False),
        sa.Column("signature_id", sa.Uuid(), nullable=True),
        sa.Column("photo_id", sa.Uuid(), nullable=True),
        sa.Column("photo_sha256", sa.Text(), nullable=True),
        sa.Column("gps_lat", sa.Numeric(9, 6), nullable=True),
        sa.Column("gps_lng", sa.Numeric(9, 6), nullable=True),
        sa.Column("gps_accuracy_m", sa.Integer(), nullable=True),
        sa.Column("distance_m", sa.Integer(), nullable=True),
        sa.Column("needs_review", sa.Boolean(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delete_after", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        _fk("proof_of_delivery", "stop_id", "delivery_stop"),
        _fk("proof_of_delivery", "signature_id", "media_asset"),
        _fk("proof_of_delivery", "photo_id", "media_asset"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proof_of_delivery")),
        sa.UniqueConstraint("stop_id", name=op.f("uq_proof_of_delivery_stop_id")),
        sa.UniqueConstraint("photo_sha256", name=op.f("uq_proof_of_delivery_photo_sha256")),
        sa.UniqueConstraint("signature_id", name=op.f("uq_proof_of_delivery_signature_id")),
        sa.UniqueConstraint("photo_id", name=op.f("uq_proof_of_delivery_photo_id")),
    )
    op.create_index("ix_proof_of_delivery_delete_after", "proof_of_delivery", ["delete_after"])

    op.create_table(
        "cod_handover",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("expected_paise", sa.BigInteger(), nullable=False),
        sa.Column("cash_received_paise", sa.BigInteger(), nullable=False),
        sa.Column("upi_received_paise", sa.BigInteger(), nullable=False),
        sa.Column("received_by_id", sa.Uuid(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "expected_paise >= 0 AND cash_received_paise >= 0 AND upi_received_paise >= 0",
            name=op.f("ck_cod_handover_amounts"),
        ),
        sa.CheckConstraint(
            "cash_received_paise + upi_received_paise = expected_paise OR note IS NOT NULL",
            name=op.f("ck_cod_handover_variance_note"),
        ),
        _fk("cod_handover", "batch_id", "delivery_batch"),
        _fk("cod_handover", "received_by_id", "app_user"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cod_handover")),
        sa.UniqueConstraint("batch_id", name=op.f("uq_cod_handover_batch_id")),
    )
    op.create_index("ix_cod_handover_received_by_id", "cod_handover", ["received_by_id"])


def downgrade() -> None:
    for table in (
        "cod_handover",
        "proof_of_delivery",
        "delivery_stop",
        "delivery_batch",
        "media_asset",
    ):
        op.drop_table(table)
    op.drop_constraint(op.f("ck_order_item_accepted_qty"), "order_item")
    op.drop_constraint(op.f("ck_order_item_packed_qty"), "order_item")
    op.drop_column("order_item", "accepted_qty")
    op.drop_column("order_item", "packed_qty")
    op.drop_column("service_area", "geo_lng")
    op.drop_column("service_area", "geo_lat")
    op.drop_column("app_user", "staff_name")
