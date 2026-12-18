"""Order-First (3-field), 1-Tap Repeat Order, and Auto-Bill routes."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Order, User
from app.schemas import (
    AutoBillOut,
    OrderBillAttach,
    OrderCreate,
    OrderOut,
    OrderRepeatRequest,
    OrderRushUpdate,
    OrderStatusType,
)
from app.security import require_roles
from app.services.audit import record_audit_log
from app.services.operations import (
    create_order_op,
    load_order_or_404,
    repeat_order_op,
    serialize_order,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> OrderOut:
    order_out, was_duplicate = create_order_op(db, payload=payload, actor=current_user)
    if was_duplicate:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return order_out


@router.post("/{order_id}/repeat", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def repeat_order(
    order_id: int,
    payload: OrderRepeatRequest,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> OrderOut:
    order_out, was_duplicate = repeat_order_op(
        db,
        source_order_id=order_id,
        payload=payload,
        actor=current_user,
    )
    if was_duplicate:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return order_out


@router.get("", response_model=list[OrderOut])
def list_orders(
    status_filter: OrderStatusType | None = Query(default=None, alias="status"),
    customer_id: int | None = Query(default=None, gt=0),
    rush_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> list[OrderOut]:
    stmt = (
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.stages))
        .order_by(Order.is_rush.desc(), Order.due_date.asc(), Order.id.desc())
    )
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)
    if rush_only:
        stmt = stmt.where(Order.is_rush.is_(True))

    orders = db.scalars(stmt).all()
    return [serialize_order(db, order) for order in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> OrderOut:
    order = load_order_or_404(db, order_id)
    return serialize_order(db, order)


@router.patch("/{order_id}/rush", response_model=OrderOut)
def toggle_rush_flag(
    order_id: int,
    payload: OrderRushUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> OrderOut:
    order = load_order_or_404(db, order_id)
    order.is_rush = payload.is_rush
    record_audit_log(
        db,
        user_id=current_user.id,
        action="order_rush_updated",
        entity_type="order",
        entity_id=order.id,
        details={"is_rush": payload.is_rush},
    )
    db.commit()
    return serialize_order(db, load_order_or_404(db, order_id))


@router.patch("/{order_id}/bill", response_model=OrderOut)
def attach_bill_number(
    order_id: int,
    payload: OrderBillAttach,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> OrderOut:
    """Attach final bill number after work completes (Order-First, Bill-Later)."""
    order = load_order_or_404(db, order_id)
    order.bill_number = payload.bill_number.strip()
    if payload.unit_price_inr is not None:
        order.unit_price_inr = payload.unit_price_inr
        order.total_amount_inr = (Decimal(order.quantity) * payload.unit_price_inr).quantize(Decimal("0.01"))
    record_audit_log(
        db,
        user_id=current_user.id,
        action="order_bill_attached",
        entity_type="order",
        entity_id=order.id,
        details={"bill_number": order.bill_number, "total_amount_inr": str(order.total_amount_inr)},
    )
    db.commit()
    return serialize_order(db, load_order_or_404(db, order_id))


@router.post("/{order_id}/auto-bill", response_model=AutoBillOut)
def generate_auto_bill(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> AutoBillOut:
    """Auto-generate a ready-to-print final bill summary from tracked DB records."""
    order = load_order_or_404(db, order_id)
    if not order.bill_number:
        order.bill_number = f"BILL-{order.id:04d}"
        record_audit_log(
            db,
            user_id=current_user.id,
            action="auto_bill_generated",
            entity_type="order",
            entity_id=order.id,
            details={"bill_number": order.bill_number},
        )
        db.commit()
        order = load_order_or_404(db, order_id)

    order_out = serialize_order(db, order)
    if order_out.unit_price_inr <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Set unit_price_inr on the order before generating final bill.",
        )

    return AutoBillOut(
        order_id=order_out.id,
        order_code=order_out.order_code,
        bill_number=order_out.bill_number or f"BILL-{order_out.id:04d}",
        customer_name=order.customer.name,
        customer_city=order.customer.city,
        style_name=order_out.style_name,
        color=order_out.color,
        fabric_gsm=order_out.fabric_gsm,
        quantity=order_out.quantity,
        unit_price_inr=order_out.unit_price_inr,
        total_amount_inr=order_out.total_amount_inr,
        paid_amount_inr=order_out.paid_amount_inr,
        balance_inr=order_out.balance_inr,
        generated_at=datetime.now(timezone.utc),
    )
