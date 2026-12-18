"""Payment recording and verified pending INR dues routes."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Order, Payment, User
from app.schemas import PaymentCreate, PaymentOut, PendingDueItem
from app.security import require_roles
from app.services.operations import record_payment_op, serialize_order

router = APIRouter(prefix="/payments", tags=["Payments & INR Ledger"])


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentCreate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> PaymentOut:
    payment_out, was_duplicate = record_payment_op(db, payload=payload, actor=current_user)
    if was_duplicate:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return payment_out


@router.get("", response_model=list[PaymentOut])
def list_payments(
    order_id: int | None = Query(default=None, gt=0),
    customer_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager")),
) -> list[PaymentOut]:
    stmt = select(Payment).order_by(Payment.paid_at.desc(), Payment.id.desc())
    if order_id:
        stmt = stmt.where(Payment.order_id == order_id)
    if customer_id:
        stmt = stmt.where(Payment.customer_id == customer_id)
    rows = db.scalars(stmt).all()
    return [PaymentOut.model_validate(r) for r in rows]


@router.get("/pending-dues", response_model=list[PendingDueItem])
def list_pending_dues(
    overdue_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager")),
) -> list[PendingDueItem]:
    """Compute exact unpaid INR balances strictly from PostgreSQL orders & payments."""
    today = date.today()
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.stages))
        .where(Order.status != "cancelled")
        .order_by(Order.due_date.asc(), Order.id.asc())
    ).all()

    dues: list[PendingDueItem] = []
    for order in orders:
        serialized = serialize_order(db, order)
        if serialized.balance_inr <= Decimal("0.00"):
            continue
        days_past_due = max(0, (today - order.due_date).days)
        if overdue_only and days_past_due == 0:
            continue
        dues.append(
            PendingDueItem(
                order_id=order.id,
                order_code=order.order_code,
                customer_id=order.customer_id,
                customer_name=order.customer.name,
                due_date=order.due_date,
                days_past_due=days_past_due,
                total_amount_inr=serialized.total_amount_inr,
                paid_amount_inr=serialized.paid_amount_inr,
                balance_inr=serialized.balance_inr,
            )
        )
    return dues
