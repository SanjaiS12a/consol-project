"""Initial TextileOS Phase 1 schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("assigned_stage", sa.String(length=20), nullable=True),
        sa.Column("preferred_language", sa.String(length=8), nullable=False, server_default="ta"),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('owner', 'manager', 'stage_lead')", name="ck_users_role"),
        sa.CheckConstraint(
            "assigned_stage IS NULL OR assigned_stage IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')",
            name="ck_users_assigned_stage",
        ),
        sa.CheckConstraint("preferred_language IN ('ta', 'en')", name="ck_users_language"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"])

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False, server_default="Kerala"),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("gst_number", sa.String(length=32), nullable=True),
        sa.Column("credit_limit_inr", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("credit_limit_inr >= 0", name="ck_customers_credit_limit"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customers_name", "customers", ["name"])

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_code", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("style_name", sa.String(length=120), nullable=False),
        sa.Column("color", sa.String(length=60), nullable=False),
        sa.Column("fabric_gsm", sa.Integer(), nullable=False),
        sa.Column("size_breakdown", sa.JSON(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_inr", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_amount_inr", sa.Numeric(14, 2), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_rush", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("bill_number", sa.String(length=64), nullable=True),
        sa.Column("cloned_from_order_id", sa.Integer(), nullable=True),
        sa.Column("client_event_id", sa.String(length=64), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("fabric_gsm > 0", name="ck_orders_gsm"),
        sa.CheckConstraint("quantity > 0", name="ck_orders_quantity"),
        sa.CheckConstraint("unit_price_inr >= 0", name="ck_orders_unit_price"),
        sa.CheckConstraint("total_amount_inr >= 0", name="ck_orders_total_amount"),
        sa.CheckConstraint(
            "status IN ('pending', 'in_production', 'completed', 'dispatched', 'cancelled')",
            name="ck_orders_status",
        ),
        sa.ForeignKeyConstraint(["cloned_from_order_id"], ["orders.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_event_id"),
        sa.UniqueConstraint("order_code"),
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_index("ix_orders_due_date", "orders", ["due_date"])
    op.create_index("ix_orders_status", "orders", ["status"])

    op.create_table(
        "production_stages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("stage_name", sa.String(length=20), nullable=False),
        sa.Column("stage_order", sa.SmallInteger(), nullable=False),
        sa.Column("target_qty", sa.Integer(), nullable=False),
        sa.Column("completed_qty", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "stage_name IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')",
            name="ck_stages_name",
        ),
        sa.CheckConstraint("stage_order BETWEEN 1 AND 5", name="ck_stages_order"),
        sa.CheckConstraint("target_qty > 0", name="ck_stages_target_qty"),
        sa.CheckConstraint("completed_qty >= 0", name="ck_stages_completed_qty"),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'done')", name="ck_stages_status"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", "stage_name", name="uq_order_stage"),
    )
    op.create_index("ix_production_stages_order_id", "production_stages", ["order_id"])

    op.create_table(
        "fabric_stock",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("fabric_type", sa.String(length=80), nullable=False),
        sa.Column("color", sa.String(length=60), nullable=False),
        sa.Column("gsm", sa.Integer(), nullable=False),
        sa.Column("available_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("consumed_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("scrap_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("reorder_threshold_kg", sa.Numeric(12, 2), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("gsm > 0", name="ck_fabric_gsm"),
        sa.CheckConstraint("available_kg >= 0", name="ck_fabric_available_kg"),
        sa.CheckConstraint("consumed_kg >= 0", name="ck_fabric_consumed_kg"),
        sa.CheckConstraint("scrap_kg >= 0", name="ck_fabric_scrap_kg"),
        sa.CheckConstraint("reorder_threshold_kg >= 0", name="ck_fabric_reorder_kg"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("amount_inr", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_type", sa.String(length=20), nullable=False),
        sa.Column("payment_mode", sa.String(length=24), nullable=False),
        sa.Column("reference_note", sa.String(length=200), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("client_event_id", sa.String(length=64), nullable=True),
        sa.Column("recorded_by", sa.Integer(), nullable=False),
        sa.CheckConstraint("amount_inr > 0", name="ck_payments_amount"),
        sa.CheckConstraint("payment_type IN ('advance', 'partial', 'final')", name="ck_payments_type"),
        sa.CheckConstraint(
            "payment_mode IN ('cash', 'upi', 'bank_transfer', 'cheque')",
            name="ck_payments_mode",
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_event_id"),
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index("ix_payments_customer_id", "payments", ["customer_id"])

    op.create_table(
        "sync_events",
        sa.Column("client_event_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("actor_user_id", sa.Integer(), nullable=False),
        sa.Column("response_payload", sa.JSON(), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("client_event_id"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("client_event_id", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_entity_type", "audit_logs", ["entity_type"])
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("sync_events")
    op.drop_table("payments")
    op.drop_table("fabric_stock")
    op.drop_table("production_stages")
    op.drop_table("orders")
    op.drop_table("customers")
    op.drop_table("users")
