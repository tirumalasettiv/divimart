"""Shop: accounts, catalog, cart, slots, orders and payments, with the data the shop starts from."""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_shop"
down_revision: str | None = "0001_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Created once by hand, because several tables share them.
USER_ROLE = postgresql.ENUM(name="user_role", create_type=False)
ORDER_STATUS = postgresql.ENUM(
    "pending_payment",
    "confirmed",
    "payment_expired",
    "cancelled",
    "locked",
    "packed",
    "out_for_delivery",
    "delivered",
    "partially_delivered",
    "failed",
    name="order_status",
    create_type=False,
)
PAYMENT_METHOD = postgresql.ENUM("razorpay", "cod", name="payment_method", create_type=False)


def _timestamps() -> list[sa.Column[Any]]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    ORDER_STATUS.create(op.get_bind())
    PAYMENT_METHOD.create(op.get_bind())
    op.execute("CREATE SEQUENCE order_number_seq")
    op.create_table(
        "app_user",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("mobile_e164", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", USER_ROLE, server_default="customer", nullable=False),
        sa.Column("mobile_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("language", sa.Text(), server_default="en", nullable=False),
        *_timestamps(),
        sa.CheckConstraint("language IN ('en','te')", name=op.f("ck_app_user_language")),
        sa.CheckConstraint(
            "mobile_e164 ~ '^\\+91[6-9][0-9]{9}$'", name=op.f("ck_app_user_mobile_e164")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_user")),
        sa.UniqueConstraint("mobile_e164", name=op.f("uq_app_user_mobile_e164")),
    )
    op.create_table(
        "category",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("cod_eligible", sa.Boolean(), server_default="false", nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category")),
        sa.UniqueConstraint("slug", name=op.f("uq_category_slug")),
    )
    op.create_table(
        "delivery_slot",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("cutoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivery_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('scheduled','open','closed','dispatched','completed')",
            name=op.f("ck_delivery_slot_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_delivery_slot")),
        sa.UniqueConstraint("week_start", name=op.f("uq_delivery_slot_week_start")),
    )
    op.create_index(
        "uq_delivery_slot_one_open",
        "delivery_slot",
        [sa.literal_column("(true)")],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_table(
        "login_attempt",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("mobile_e164", sa.Text(), nullable=False),
        sa.Column("succeeded", sa.Boolean(), nullable=False),
        sa.Column("ip", postgresql.INET(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_attempt")),
    )
    op.create_index(
        "ix_login_attempt_ip_created_at", "login_attempt", ["ip", "created_at"], unique=False
    )
    op.create_index(
        "ix_login_attempt_mobile_e164_created_at",
        "login_attempt",
        ["mobile_e164", "created_at"],
        unique=False,
    )
    op.create_table(
        "otp_challenge",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("mobile_e164", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("otp_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requester_ip", postgresql.INET(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("purpose IN ('signup','reset')", name=op.f("ck_otp_challenge_purpose")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_otp_challenge")),
    )
    op.create_index(
        "ix_otp_challenge_mobile_e164_created_at",
        "otp_challenge",
        ["mobile_e164", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_otp_challenge_requester_ip_created_at",
        "otp_challenge",
        ["requester_ip", "created_at"],
        unique=False,
    )
    op.create_table(
        "schedule_setting",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cutoff_weekday", sa.Integer(), nullable=False),
        sa.Column("cutoff_time", sa.Time(), nullable=False),
        sa.Column("delivery_weekday", sa.Integer(), nullable=False),
        sa.Column("holidays", postgresql.ARRAY(sa.Date()), server_default="{}", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "cutoff_weekday >= 0 AND cutoff_weekday < delivery_weekday AND delivery_weekday <= 6",
            name=op.f("ck_schedule_setting_weekdays"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_setting")),
    )
    op.create_index(
        "uq_schedule_setting_one_row",
        "schedule_setting",
        [sa.literal_column("(true)")],
        unique=True,
    )
    op.create_table(
        "service_area",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("pincode", sa.Text(), nullable=False),
        sa.Column("village_en", sa.Text(), nullable=False),
        sa.Column("village_te", sa.Text(), nullable=False),
        sa.Column("town", sa.Text(), nullable=False),
        sa.Column("route_code", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "town IN ('Avanigadda','Nizampatnam','Repalle','Nagayalanka')",
            name=op.f("ck_service_area_town"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_area")),
        sa.UniqueConstraint(
            "pincode", "village_en", name=op.f("uq_service_area_pincode_village_en")
        ),
    )
    op.create_table(
        "service_waitlist",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("mobile_e164", sa.Text(), nullable=False),
        sa.Column("pincode", sa.Text(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_waitlist")),
        sa.UniqueConstraint(
            "mobile_e164", "pincode", name=op.f("uq_service_waitlist_mobile_e164_pincode")
        ),
    )
    op.create_index("ix_service_waitlist_pincode", "service_waitlist", ["pincode"], unique=False)
    op.create_table(
        "webhook_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("event_id", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "provider IN ('razorpay','msg91')", name=op.f("ck_webhook_event_provider")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webhook_event")),
        sa.UniqueConstraint(
            "provider", "event_id", name=op.f("uq_webhook_event_provider_event_id")
        ),
    )
    op.create_table(
        "address",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("service_area_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_name", sa.Text(), nullable=False),
        sa.Column("recipient_mobile_e164", sa.Text(), nullable=False),
        sa.Column("line1", sa.Text(), nullable=False),
        sa.Column("landmark", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["service_area_id"],
            ["service_area.id"],
            name=op.f("fk_address_service_area_id_service_area"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_address_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_address")),
    )
    op.create_index("ix_address_service_area_id", "address", ["service_area_id"], unique=False)
    op.create_index("ix_address_user_id", "address", ["user_id"], unique=False)
    op.create_index(
        "uq_address_default",
        "address",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_default AND deleted_at IS NULL"),
    )
    op.create_table(
        "customer_order",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_number", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("slot_id", sa.Uuid(), nullable=False),
        sa.Column("status", ORDER_STATUS, nullable=False),
        sa.Column("pay_all_online", sa.Boolean(), nullable=False),
        sa.Column("address_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("subtotal_paise", sa.BigInteger(), nullable=False),
        sa.Column("delivery_fee_paise", sa.BigInteger(), nullable=False),
        sa.Column("total_paise", sa.BigInteger(), nullable=False),
        sa.Column("online_payable_paise", sa.BigInteger(), nullable=False),
        sa.Column("cod_payable_paise", sa.BigInteger(), nullable=False),
        sa.Column("payment_expires_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "online_payable_paise + cod_payable_paise = total_paise",
            name=op.f("ck_customer_order_split_matches"),
        ),
        sa.CheckConstraint(
            "subtotal_paise >= 0 AND delivery_fee_paise >= 0 "
            "AND online_payable_paise >= 0 AND cod_payable_paise >= 0",
            name=op.f("ck_customer_order_amounts"),
        ),
        sa.CheckConstraint(
            "total_paise = subtotal_paise + delivery_fee_paise",
            name=op.f("ck_customer_order_total_matches"),
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"],
            ["delivery_slot.id"],
            name=op.f("fk_customer_order_slot_id_delivery_slot"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_customer_order_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_order")),
        sa.UniqueConstraint("order_number", name=op.f("uq_customer_order_order_number")),
    )
    op.create_index(
        "ix_customer_order_slot_status", "customer_order", ["slot_id", "status"], unique=False
    )
    op.create_index("ix_customer_order_user_id", "customer_order", ["user_id"], unique=False)
    op.create_table(
        "customer_profile",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_version", sa.Text(), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cod_defaulter", sa.Boolean(), server_default="false", nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_customer_profile_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_customer_profile")),
    )
    op.create_table(
        "product",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cod_eligible_override", sa.Boolean(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default="false", nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["category.id"],
            name=op.f("fk_product_category_id_category"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product")),
        sa.UniqueConstraint("slug", name=op.f("uq_product_slug")),
    )
    op.create_index("ix_product_category_id", "product", ["category_id"], unique=False)
    op.create_table(
        "refresh_token",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_refresh_token_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_token")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_token_token_hash")),
    )
    op.create_index("ix_refresh_token_family_id", "refresh_token", ["family_id"], unique=False)
    op.create_index("ix_refresh_token_user_id", "refresh_token", ["user_id"], unique=False)
    op.create_table(
        "order_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("status", ORDER_STATUS, nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["customer_order.id"],
            name=op.f("fk_order_event_order_id_customer_order"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_event")),
    )
    op.create_index("ix_order_event_order_id", "order_event", ["order_id"], unique=False)
    op.create_table(
        "payment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("method", PAYMENT_METHOD, nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("razorpay_order_id", sa.Text(), nullable=True),
        sa.Column("razorpay_payment_id", sa.Text(), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('created','captured','failed','cod_pending','cod_collected','cod_failed')",
            name=op.f("ck_payment_status"),
        ),
        sa.CheckConstraint("amount_paise > 0", name=op.f("ck_payment_amount_paise")),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["customer_order.id"],
            name=op.f("fk_payment_order_id_customer_order"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment")),
        sa.UniqueConstraint("order_id", "method", name=op.f("uq_payment_order_id_method")),
        sa.UniqueConstraint("razorpay_order_id", name=op.f("uq_payment_razorpay_order_id")),
        sa.UniqueConstraint("razorpay_payment_id", name=op.f("uq_payment_razorpay_payment_id")),
    )
    op.create_table(
        "product_variant",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.Text(), nullable=False),
        sa.Column("pack_label_en", sa.Text(), nullable=False),
        sa.Column("pack_label_te", sa.Text(), nullable=False),
        sa.Column("note_en", sa.Text(), nullable=True),
        sa.Column("note_te", sa.Text(), nullable=True),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.Column("pack_qty", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column("mrp_paise", sa.BigInteger(), nullable=False),
        sa.Column("price_paise", sa.BigInteger(), nullable=False),
        sa.Column("stock_qty", sa.Integer(), nullable=False),
        sa.Column("reserved_qty", sa.Integer(), server_default="0", nullable=False),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "unit IN ('g','kg','ml','l','piece','dozen')", name=op.f("ck_product_variant_unit")
        ),
        sa.CheckConstraint("pack_qty > 0", name=op.f("ck_product_variant_pack_qty")),
        sa.CheckConstraint(
            "price_paise > 0 AND price_paise <= mrp_paise",
            name=op.f("ck_product_variant_price_paise"),
        ),
        sa.CheckConstraint(
            "reserved_qty >= 0 AND reserved_qty <= stock_qty",
            name=op.f("ck_product_variant_reserved_qty"),
        ),
        sa.CheckConstraint("stock_qty >= 0", name=op.f("ck_product_variant_stock_qty")),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["product.id"],
            name=op.f("fk_product_variant_product_id_product"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_variant")),
        sa.UniqueConstraint("sku", name=op.f("uq_product_variant_sku")),
    )
    op.create_index(
        "ix_product_variant_product_id", "product_variant", ["product_id"], unique=False
    )
    op.create_table(
        "cart_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("seen_price_paise", sa.BigInteger(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("qty BETWEEN 1 AND 20", name=op.f("ck_cart_item_qty")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_cart_item_user_id_app_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variant.id"],
            name=op.f("fk_cart_item_variant_id_product_variant"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cart_item")),
        sa.UniqueConstraint("user_id", "variant_id", name=op.f("uq_cart_item_user_id_variant_id")),
    )
    op.create_index("ix_cart_item_variant_id", "cart_item", ["variant_id"], unique=False)
    op.create_table(
        "order_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_te", sa.Text(), nullable=False),
        sa.Column("pack_label_en", sa.Text(), nullable=False),
        sa.Column("pack_label_te", sa.Text(), nullable=False),
        sa.Column("unit_price_paise", sa.BigInteger(), nullable=False),
        sa.Column("mrp_paise", sa.BigInteger(), nullable=False),
        sa.Column("cod_eligible", sa.Boolean(), nullable=False),
        sa.Column("ordered_qty", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("ordered_qty > 0", name=op.f("ck_order_item_ordered_qty")),
        sa.CheckConstraint("unit_price_paise > 0", name=op.f("ck_order_item_unit_price_paise")),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["customer_order.id"],
            name=op.f("fk_order_item_order_id_customer_order"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variant.id"],
            name=op.f("fk_order_item_variant_id_product_variant"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_item")),
    )
    op.create_index("ix_order_item_order_id", "order_item", ["order_id"], unique=False)
    op.create_index("ix_order_item_variant_id", "order_item", ["variant_id"], unique=False)
    op.create_table(
        "stock_movement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "kind IN ('receive','reserve','release','pack','adjust')",
            name=op.f("ck_stock_movement_kind"),
        ),
        sa.CheckConstraint("qty > 0", name=op.f("ck_stock_movement_qty")),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variant.id"],
            name=op.f("fk_stock_movement_variant_id_product_variant"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_movement")),
    )
    op.create_index("ix_stock_movement_order_id", "stock_movement", ["order_id"], unique=False)
    op.create_index("ix_stock_movement_variant_id", "stock_movement", ["variant_id"], unique=False)

    op.execute("""
        INSERT INTO category (id, slug, name_en, name_te, sort_order, cod_eligible) VALUES
            (uuidv7(), 'rice', 'Rice', 'బియ్యం', 1, true),
            (uuidv7(), 'pulses', 'Pulses', 'పప్పులు', 2, true),
            (uuidv7(), 'vegetables', 'Vegetables', 'కూరగాయలు', 3, false)
    """)
    # One row per town until the owner confirms the village list (O7). 522314 and 521120 are
    # placeholder pincodes to confirm before the pilot.
    op.execute("""
        INSERT INTO service_area (id, pincode, village_en, village_te, town, route_code) VALUES
            (uuidv7(), '521121', 'Avanigadda', 'అవనిగడ్డ', 'Avanigadda', 'AVG'),
            (uuidv7(), '522314', 'Nizampatnam', 'నిజాంపట్నం', 'Nizampatnam', 'NZP'),
            (uuidv7(), '522265', 'Repalle', 'రేపల్లె', 'Repalle', 'RPL'),
            (uuidv7(), '521120', 'Nagayalanka', 'నాగాయలంక', 'Nagayalanka', 'NGY')
    """)
    # Orders close Friday 17:00 India time, delivery is on Sunday. Monday is 0.
    op.execute("""
        INSERT INTO schedule_setting (id, cutoff_weekday, cutoff_time, delivery_weekday)
        VALUES (uuidv7(), 4, '17:00', 6)
    """)


def downgrade() -> None:
    op.drop_index("ix_stock_movement_variant_id", table_name="stock_movement")
    op.drop_index("ix_stock_movement_order_id", table_name="stock_movement")
    op.drop_table("stock_movement")
    op.drop_index("ix_order_item_variant_id", table_name="order_item")
    op.drop_index("ix_order_item_order_id", table_name="order_item")
    op.drop_table("order_item")
    op.drop_index("ix_cart_item_variant_id", table_name="cart_item")
    op.drop_table("cart_item")
    op.drop_index("ix_product_variant_product_id", table_name="product_variant")
    op.drop_table("product_variant")
    op.drop_table("payment")
    op.drop_index("ix_order_event_order_id", table_name="order_event")
    op.drop_table("order_event")
    op.drop_index("ix_refresh_token_user_id", table_name="refresh_token")
    op.drop_index("ix_refresh_token_family_id", table_name="refresh_token")
    op.drop_table("refresh_token")
    op.drop_index("ix_product_category_id", table_name="product")
    op.drop_table("product")
    op.drop_table("customer_profile")
    op.drop_index("ix_customer_order_user_id", table_name="customer_order")
    op.drop_index("ix_customer_order_slot_status", table_name="customer_order")
    op.drop_table("customer_order")
    op.drop_index(
        "uq_address_default",
        table_name="address",
        postgresql_where=sa.text("is_default AND deleted_at IS NULL"),
    )
    op.drop_index("ix_address_user_id", table_name="address")
    op.drop_index("ix_address_service_area_id", table_name="address")
    op.drop_table("address")
    op.drop_table("webhook_event")
    op.drop_index("ix_service_waitlist_pincode", table_name="service_waitlist")
    op.drop_table("service_waitlist")
    op.drop_table("service_area")
    op.drop_index("uq_schedule_setting_one_row", table_name="schedule_setting")
    op.drop_table("schedule_setting")
    op.drop_index("ix_otp_challenge_requester_ip_created_at", table_name="otp_challenge")
    op.drop_index("ix_otp_challenge_mobile_e164_created_at", table_name="otp_challenge")
    op.drop_table("otp_challenge")
    op.drop_index("ix_login_attempt_mobile_e164_created_at", table_name="login_attempt")
    op.drop_index("ix_login_attempt_ip_created_at", table_name="login_attempt")
    op.drop_table("login_attempt")
    op.drop_index(
        "uq_delivery_slot_one_open",
        table_name="delivery_slot",
        postgresql_where=sa.text("status = 'open'"),
    )
    op.drop_table("delivery_slot")
    op.drop_table("category")
    op.drop_table("app_user")
    op.execute("DROP SEQUENCE order_number_seq")
    PAYMENT_METHOD.drop(op.get_bind())
    ORDER_STATUS.drop(op.get_bind())
