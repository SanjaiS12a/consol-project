"""Shared transactional domain operations for REST APIs and offline batch sync."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    STAGE_SEQUENCE,
    Customer,
    FabricStock,
    Order,
    Payment,
    ProductionStage,
    User,
)
from app.schemas import (
    FabricStockOut,
    FabricUsageLog,
    OrderCreate,
    OrderOut,
    OrderRepeatRequest,
    PaymentCreate,
    PaymentOut,
    StageOut,
    StageTapUpdate,
)
from app.services.audit import record_audit_log
from app.services.sync import get_existing_sync_event, save_sync_event


def _order_paid_amount(db: Session, order_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(Payment.order_id == order_id)
    )
    return Decimal(total or 0).quantize(Decimal("0.01"))


def serialize_order(db: Session, order: Order) -> OrderOut:
    paid = _order_paid_amount(db, order.id)
    total = Decimal(order.total_amount_inr).quantize(Decimal("0.01"))
    balance = max(Decimal("0.00"), (total - paid).quantize(Decimal("0.01")))
    stages = sorted(order.stages, key=lambda s: s.stage_order)
    return OrderOut(
        id=order.id,
        order_code=order.order_code,
        customer_id=order.customer_id,
        customer_name=order.customer.name,
        style_name=order.style_name,
        color=order.color,
        fabric_gsm=order.fabric_gsm,
        size_breakdown=order.size_breakdown or {},
        quantity=order.quantity,
        unit_price_inr=Decimal(order.unit_price_inr).quantize(Decimal("0.01")),
        total_amount_inr=total,
        paid_amount_inr=paid,
        balance_inr=balance,
        due_date=order.due_date,
        status=order.status,
        is_rush=order.is_rush,
        bill_number=order.bill_number,
        cloned_from_order_id=order.cloned_from_order_id,
        created_at=order.created_at,
        updated_at=order.updated_at,
        stages=[StageOut.model_validate(s) for s in stages],
    )


def load_order_or_404(db: Session, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.stages))
        .where(Order.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


def create_order_op(
    db: Session,
    *,
    payload: OrderCreate,
    actor: User,
    cloned_from_order_id: int | None = None,
) -> tuple[OrderOut, bool]:
    """Create an order with 5 production stages and optional advance payment (idempotent)."""
    existing_sync = get_existing_sync_event(db, payload.client_event_id)
    if existing_sync is not None:
        return OrderOut.model_validate(existing_sync.response_payload), True

    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    total_amount = (Decimal(payload.quantity) * payload.unit_price_inr).quantize(Decimal("0.01"))
    order = Order(
        order_code="TEMP",
        customer_id=customer.id,
        style_name=payload.style_name,
        color=payload.color,
        fabric_gsm=payload.fabric_gsm,
        size_breakdown=payload.size_breakdown,
        quantity=payload.quantity,
        unit_price_inr=payload.unit_price_inr,
        total_amount_inr=total_amount,
        due_date=payload.due_date,
        status="pending",
        is_rush=payload.is_rush,
        cloned_from_order_id=cloned_from_order_id,
        client_event_id=payload.client_event_id,
        created_by=actor.id,
    )
    db.add(order)
    db.flush()
    order.order_code = f"ORD-{order.id:04d}"

    for idx, stage_name in enumerate(STAGE_SEQUENCE, start=1):
        db.add(
            ProductionStage(
                order_id=order.id,
                stage_name=stage_name,
                stage_order=idx,
                target_qty=order.quantity,
                completed_qty=0,
                status="pending",
            )
        )

    if payload.advance_amount_inr is not None:
        db.add(
            Payment(
                order_id=order.id,
                customer_id=customer.id,
                amount_inr=payload.advance_amount_inr,
                payment_type="advance",
                payment_mode=payload.advance_mode,
                reference_note="Initial order advance",
                recorded_by=actor.id,
            )
        )

    db.flush()
    loaded = load_order_or_404(db, order.id)
    result = serialize_order(db, loaded)

    record_audit_log(
        db,
        user_id=actor.id,
        action="repeat_order_created" if cloned_from_order_id else "order_created",
        entity_type="order",
        entity_id=order.id,
        client_event_id=payload.client_event_id,
        details={
            "order_code": order.order_code,
            "customer_id": customer.id,
            "quantity": order.quantity,
            "cloned_from_order_id": cloned_from_order_id,
        },
    )
    save_sync_event(
        db,
        client_event_id=payload.client_event_id,
        event_type="create_order",
        entity_type="order",
        entity_id=order.id,
        actor_user_id=actor.id,
        response_payload=result.model_dump(mode="json"),
    )
    db.commit()
    return result, False


def repeat_order_op(
    db: Session,
    *,
    source_order_id: int,
    payload: OrderRepeatRequest,
    actor: User,
) -> tuple[OrderOut, bool]:
    """1-tap clone of an existing order's specs, color, GSM, sizes, and rate."""
    existing_sync = get_existing_sync_event(db, payload.client_event_id)
    if existing_sync is not None:
        return OrderOut.model_validate(existing_sync.response_payload), True

    source = load_order_or_404(db, source_order_id)
    cloned_payload = OrderCreate(
        customer_id=source.customer_id,
        quantity=payload.quantity or source.quantity,
        due_date=payload.due_date,
        style_name=source.style_name,
        color=source.color,
        fabric_gsm=source.fabric_gsm,
        size_breakdown=dict(source.size_breakdown or {}),
        unit_price_inr=source.unit_price_inr,
        is_rush=payload.is_rush,
        advance_amount_inr=payload.advance_amount_inr,
        client_event_id=payload.client_event_id,
    )
    return create_order_op(
        db,
        payload=cloned_payload,
        actor=actor,
        cloned_from_order_id=source.id,
    )


def apply_stage_tap_op(
    db: Session,
    *,
    order_id: int,
    stage_name: str,
    payload: StageTapUpdate,
    actor: User,
) -> tuple[StageOut, bool]:
    """Apply +50 / +100 / Done tap to a production stage (idempotent by client_event_id)."""
    existing_sync = get_existing_sync_event(db, payload.client_event_id)
    if existing_sync is not None:
        return StageOut.model_validate(existing_sync.response_payload), True

    if actor.role == "stage_lead" and actor.assigned_stage and actor.assigned_stage != stage_name:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Stage lead is assigned to '{actor.assigned_stage}', not '{stage_name}'.",
        )

    order = load_order_or_404(db, order_id)
    stage = next((s for s in order.stages if s.stage_name == stage_name), None)
    if stage is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Production stage not found.")

    if payload.mark_done:
        stage.completed_qty = stage.target_qty
        stage.status = "done"
    else:
        stage.completed_qty = min(stage.target_qty, stage.completed_qty + payload.delta_qty)
        stage.status = "done" if stage.completed_qty >= stage.target_qty else "in_progress"

    stage.updated_by = actor.id
    stage.updated_at = datetime.now(timezone.utc)

    # Sync overall order status from stage progress
    if all(s.status == "done" for s in order.stages):
        if order.status not in ("dispatched", "cancelled"):
            order.status = "completed"
    elif any(s.completed_qty > 0 or s.status != "pending" for s in order.stages):
        if order.status == "pending":
            order.status = "in_production"

    db.flush()
    result = StageOut.model_validate(stage)

    record_audit_log(
        db,
        user_id=actor.id,
        action="stage_updated",
        entity_type="production_stage",
        entity_id=stage.id,
        client_event_id=payload.client_event_id,
        details={
            "order_id": order.id,
            "stage_name": stage_name,
            "delta_qty": payload.delta_qty,
            "mark_done": payload.mark_done,
            "completed_qty": stage.completed_qty,
            "status": stage.status,
        },
    )
    save_sync_event(
        db,
        client_event_id=payload.client_event_id,
        event_type="stage_tap",
        entity_type="production_stage",
        entity_id=stage.id,
        actor_user_id=actor.id,
        response_payload=result.model_dump(mode="json"),
    )
    db.commit()
    return result, False


def record_payment_op(
    db: Session,
    *,
    payload: PaymentCreate,
    actor: User,
) -> tuple[PaymentOut, bool]:
    """Record an advance, partial, or final INR payment (idempotent by client_event_id)."""
    existing_sync = get_existing_sync_event(db, payload.client_event_id)
    if existing_sync is not None:
        return PaymentOut.model_validate(existing_sync.response_payload), True

    order = db.get(Order, payload.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    payment = Payment(
        order_id=order.id,
        customer_id=order.customer_id,
        amount_inr=payload.amount_inr,
        payment_type=payload.payment_type,
        payment_mode=payload.payment_mode,
        reference_note=payload.reference_note,
        client_event_id=payload.client_event_id,
        recorded_by=actor.id,
    )
    db.add(payment)
    db.flush()
    result = PaymentOut.model_validate(payment)

    record_audit_log(
        db,
        user_id=actor.id,
        action="payment_recorded",
        entity_type="payment",
        entity_id=payment.id,
        client_event_id=payload.client_event_id,
        details={
            "order_id": order.id,
            "customer_id": order.customer_id,
            "amount_inr": str(payment.amount_inr),
            "payment_type": payment.payment_type,
        },
    )
    save_sync_event(
        db,
        client_event_id=payload.client_event_id,
        event_type="record_payment",
        entity_type="payment",
        entity_id=payment.id,
        actor_user_id=actor.id,
        response_payload=result.model_dump(mode="json"),
    )
    db.commit()
    return result, False


def serialize_fabric(stock: FabricStock) -> FabricStockOut:
    return FabricStockOut(
        id=stock.id,
        fabric_type=stock.fabric_type,
        color=stock.color,
        gsm=stock.gsm,
        available_kg=Decimal(stock.available_kg).quantize(Decimal("0.01")),
        consumed_kg=Decimal(stock.consumed_kg).quantize(Decimal("0.01")),
        scrap_kg=Decimal(stock.scrap_kg).quantize(Decimal("0.01")),
        reorder_threshold_kg=Decimal(stock.reorder_threshold_kg).quantize(Decimal("0.01")),
        needs_reorder=stock.available_kg <= stock.reorder_threshold_kg,
        updated_at=stock.updated_at,
    )


def apply_fabric_usage_op(
    db: Session,
    *,
    fabric_id: int,
    payload: FabricUsageLog,
    actor: User,
) -> tuple[FabricStockOut, bool]:
    """Update fabric stock intake, consumption, and scrap (idempotent by client_event_id)."""
    existing_sync = get_existing_sync_event(db, payload.client_event_id)
    if existing_sync is not None:
        return FabricStockOut.model_validate(existing_sync.response_payload), True

    stock = db.get(FabricStock, fabric_id)
    if stock is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fabric stock lot not found.")

    total_out = payload.consumed_kg + payload.scrap_kg
    new_available = Decimal(stock.available_kg) + payload.added_kg - total_out
    if new_available < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consumed + scrap kg exceeds available fabric stock.",
        )

    stock.available_kg = new_available
    stock.consumed_kg = Decimal(stock.consumed_kg) + payload.consumed_kg
    stock.scrap_kg = Decimal(stock.scrap_kg) + payload.scrap_kg
    stock.updated_at = datetime.now(timezone.utc)
    db.flush()

    result = serialize_fabric(stock)
    record_audit_log(
        db,
        user_id=actor.id,
        action="fabric_usage_logged",
        entity_type="fabric_stock",
        entity_id=stock.id,
        client_event_id=payload.client_event_id,
        details={
            "added_kg": str(payload.added_kg),
            "consumed_kg": str(payload.consumed_kg),
            "scrap_kg": str(payload.scrap_kg),
            "available_kg": str(stock.available_kg),
        },
    )
    save_sync_event(
        db,
        client_event_id=payload.client_event_id,
        event_type="fabric_usage",
        entity_type="fabric_stock",
        entity_id=stock.id,
        actor_user_id=actor.id,
        response_payload=result.model_dump(mode="json"),
    )
    db.commit()
    return result, False
