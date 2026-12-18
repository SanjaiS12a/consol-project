"""Pydantic v2 request and response schemas for TextileOS Phase 1."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RoleType = Literal["owner", "manager", "stage_lead"]
StageNameType = Literal["cutting", "printing", "stitching", "finishing", "packing"]
LanguageType = Literal["ta", "en"]
OrderStatusType = Literal["pending", "in_production", "completed", "dispatched", "cancelled"]
PaymentType = Literal["advance", "partial", "final"]
PaymentMode = Literal["cash", "upi", "bank_transfer", "cheque"]


# --- Auth & Users ---


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: RoleType
    assigned_stage: StageNameType | None = None
    preferred_language: LanguageType = "ta"

    @model_validator(mode="after")
    def validate_stage_assignment(self) -> "UserCreate":
        if self.role != "stage_lead" and self.assigned_stage is not None:
            raise ValueError("assigned_stage is only valid for stage_lead users.")
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: RoleType
    assigned_stage: StageNameType | None
    preferred_language: LanguageType
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Customers ---


class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    city: str = Field(default="Kerala", max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    gst_number: str | None = Field(default=None, max_length=32)
    credit_limit_inr: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str | None = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    city: str
    phone: str | None
    gst_number: str | None
    credit_limit_inr: Decimal
    notes: str | None
    created_at: datetime


class CustomerCreditSummary(BaseModel):
    customer_id: int
    customer_name: str
    total_orders: int
    total_billed_inr: Decimal
    total_paid_inr: Decimal
    pending_balance_inr: Decimal
    credit_limit_inr: Decimal
    over_credit_limit: bool


# --- Production Stages ---


class StageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    stage_name: StageNameType
    stage_order: int
    target_qty: int
    completed_qty: int
    status: Literal["pending", "in_progress", "done"]
    updated_by: int | None
    updated_at: datetime


class StageTapUpdate(BaseModel):
    """Fast shop-floor tap payload (+50, +100, or Done) with idempotency key."""

    delta_qty: int = Field(default=0, ge=0, le=50000)
    mark_done: bool = False
    client_event_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def require_action(self) -> "StageTapUpdate":
        if self.delta_qty == 0 and not self.mark_done:
            raise ValueError("Provide delta_qty > 0 or mark_done=true.")
        return self


# --- Orders (Order-First, Bill-Later + 1-Tap Repeat Order) ---


class OrderCreate(BaseModel):
    """Minimal 3-field Order-First creation: customer_id, quantity, due_date."""

    customer_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000000)
    due_date: date
    style_name: str = Field(default="Round-Neck T-Shirt", max_length=120)
    color: str = Field(default="Black", max_length=60)
    fabric_gsm: int = Field(default=180, gt=0, le=1000)
    size_breakdown: dict[str, int] = Field(default_factory=dict)
    unit_price_inr: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_rush: bool = False
    advance_amount_inr: Decimal | None = Field(default=None, gt=0)
    advance_mode: PaymentMode = "upi"
    client_event_id: str | None = Field(default=None, max_length=64)


class OrderRepeatRequest(BaseModel):
    """1-Tap Repeat Order template clone with optional overrides."""

    due_date: date
    quantity: int | None = Field(default=None, gt=0, le=1000000)
    is_rush: bool = False
    advance_amount_inr: Decimal | None = Field(default=None, gt=0)
    client_event_id: str | None = Field(default=None, max_length=64)


class OrderBillAttach(BaseModel):
    bill_number: str = Field(min_length=1, max_length=64)
    unit_price_inr: Decimal | None = Field(default=None, ge=0)


class OrderRushUpdate(BaseModel):
    is_rush: bool


class OrderOut(BaseModel):
    id: int
    order_code: str
    customer_id: int
    customer_name: str
    style_name: str
    color: str
    fabric_gsm: int
    size_breakdown: dict[str, int]
    quantity: int
    unit_price_inr: Decimal
    total_amount_inr: Decimal
    paid_amount_inr: Decimal
    balance_inr: Decimal
    due_date: date
    status: OrderStatusType
    is_rush: bool
    bill_number: str | None
    cloned_from_order_id: int | None
    created_at: datetime
    updated_at: datetime
    stages: list[StageOut]


class AutoBillOut(BaseModel):
    order_id: int
    order_code: str
    bill_number: str
    customer_name: str
    customer_city: str
    style_name: str
    color: str
    fabric_gsm: int
    quantity: int
    unit_price_inr: Decimal
    total_amount_inr: Decimal
    paid_amount_inr: Decimal
    balance_inr: Decimal
    generated_at: datetime


# --- Fabric Stock ---


class FabricStockCreate(BaseModel):
    fabric_type: str = Field(min_length=2, max_length=80)
    color: str = Field(min_length=1, max_length=60)
    gsm: int = Field(gt=0, le=1000)
    available_kg: Decimal = Field(ge=0)
    reorder_threshold_kg: Decimal = Field(default=Decimal("50.00"), ge=0)


class FabricUsageLog(BaseModel):
    added_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    consumed_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    scrap_kg: Decimal = Field(default=Decimal("0.00"), ge=0)
    client_event_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def require_any_change(self) -> "FabricUsageLog":
        if self.added_kg == 0 and self.consumed_kg == 0 and self.scrap_kg == 0:
            raise ValueError("Provide at least one non-zero fabric weight change.")
        return self


class FabricStockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fabric_type: str
    color: str
    gsm: int
    available_kg: Decimal
    consumed_kg: Decimal
    scrap_kg: Decimal
    reorder_threshold_kg: Decimal
    needs_reorder: bool
    updated_at: datetime


# --- Payments ---


class PaymentCreate(BaseModel):
    order_id: int = Field(gt=0)
    amount_inr: Decimal = Field(gt=0)
    payment_type: PaymentType = "partial"
    payment_mode: PaymentMode = "upi"
    reference_note: str | None = Field(default=None, max_length=200)
    client_event_id: str | None = Field(default=None, max_length=64)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    customer_id: int
    amount_inr: Decimal
    payment_type: PaymentType
    payment_mode: PaymentMode
    reference_note: str | None
    paid_at: datetime
    client_event_id: str | None
    recorded_by: int


class PendingDueItem(BaseModel):
    order_id: int
    order_code: str
    customer_id: int
    customer_name: str
    due_date: date
    days_past_due: int
    total_amount_inr: Decimal
    paid_amount_inr: Decimal
    balance_inr: Decimal


# --- Offline Batch Sync ---


class SyncEventItem(BaseModel):
    client_event_id: str = Field(min_length=8, max_length=64)
    event_type: Literal["create_order", "stage_tap", "record_payment", "fabric_usage"]
    payload: dict[str, Any]


class SyncBatchRequest(BaseModel):
    events: list[SyncEventItem] = Field(min_length=1, max_length=200)


class SyncEventResult(BaseModel):
    client_event_id: str
    event_type: str
    status: Literal["applied", "duplicate_ignored", "failed"]
    entity_type: str | None = None
    entity_id: int | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class SyncBatchResponse(BaseModel):
    total: int
    applied: int
    duplicates: int
    failed: int
    results: list[SyncEventResult]


# --- Audit Logs ---


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    action: str
    entity_type: str
    entity_id: int | None
    client_event_id: str | None
    details: dict[str, Any]
    created_at: datetime
