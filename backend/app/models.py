"""SQLAlchemy ORM models for TextileOS Phase 1."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

STAGE_SEQUENCE: tuple[str, ...] = (
    "cutting",
    "printing",
    "stitching",
    "finishing",
    "packing",
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'manager', 'stage_lead')", name="ck_users_role"),
        CheckConstraint(
            "assigned_stage IS NULL OR assigned_stage IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')",
            name="ck_users_assigned_stage",
        ),
        CheckConstraint("preferred_language IN ('ta', 'en')", name="ck_users_language"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    assigned_stage: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(8), nullable=False, default="ta")
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("credit_limit_inr >= 0", name="ck_customers_credit_limit"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Kerala")
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    gst_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    credit_limit_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    orders: Mapped[list["Order"]] = relationship(back_populates="customer")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("fabric_gsm > 0", name="ck_orders_gsm"),
        CheckConstraint("quantity > 0", name="ck_orders_quantity"),
        CheckConstraint("unit_price_inr >= 0", name="ck_orders_unit_price"),
        CheckConstraint("total_amount_inr >= 0", name="ck_orders_total_amount"),
        CheckConstraint(
            "status IN ('pending', 'in_production', 'completed', 'dispatched', 'cancelled')",
            name="ck_orders_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    style_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Round-Neck T-Shirt")
    color: Mapped[str] = mapped_column(String(60), nullable=False, default="Black")
    fabric_gsm: Mapped[int] = mapped_column(Integer, nullable=False, default=180)
    size_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    is_rush: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    bill_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cloned_from_order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    client_event_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    stages: Mapped[list["ProductionStage"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="ProductionStage.stage_order",
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="order")


class ProductionStage(Base):
    __tablename__ = "production_stages"
    __table_args__ = (
        UniqueConstraint("order_id", "stage_name", name="uq_order_stage"),
        CheckConstraint(
            "stage_name IN ('cutting', 'printing', 'stitching', 'finishing', 'packing')",
            name="ck_stages_name",
        ),
        CheckConstraint("stage_order BETWEEN 1 AND 5", name="ck_stages_order"),
        CheckConstraint("target_qty > 0", name="ck_stages_target_qty"),
        CheckConstraint("completed_qty >= 0", name="ck_stages_completed_qty"),
        CheckConstraint("status IN ('pending', 'in_progress', 'done')", name="ck_stages_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_name: Mapped[str] = mapped_column(String(20), nullable=False)
    stage_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    target_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    order: Mapped["Order"] = relationship(back_populates="stages")


class FabricStock(Base):
    __tablename__ = "fabric_stock"
    __table_args__ = (
        CheckConstraint("gsm > 0", name="ck_fabric_gsm"),
        CheckConstraint("available_kg >= 0", name="ck_fabric_available_kg"),
        CheckConstraint("consumed_kg >= 0", name="ck_fabric_consumed_kg"),
        CheckConstraint("scrap_kg >= 0", name="ck_fabric_scrap_kg"),
        CheckConstraint("reorder_threshold_kg >= 0", name="ck_fabric_reorder_kg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fabric_type: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(60), nullable=False)
    gsm: Mapped[int] = mapped_column(Integer, nullable=False)
    available_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    consumed_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    scrap_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    reorder_threshold_kg: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("50.00"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_inr > 0", name="ck_payments_amount"),
        CheckConstraint("payment_type IN ('advance', 'partial', 'final')", name="ck_payments_type"),
        CheckConstraint("payment_mode IN ('cash', 'upi', 'bank_transfer', 'cheque')", name="ck_payments_mode"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    amount_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_type: Mapped[str] = mapped_column(String(20), nullable=False, default="advance")
    payment_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="upi")
    reference_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    client_event_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="payments")


class SyncEvent(Base):
    __tablename__ = "sync_events"

    client_event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    client_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)


class AgentDraft(Base):
    """Pending 1-tap / voice confirmation draft for MCP write mutations."""

    __tablename__ = "agent_drafts"

    draft_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ta: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
