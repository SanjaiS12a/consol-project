"""Customer registration and verified INR credit ledger summary routes."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Customer, Order, Payment, User
from app.schemas import CustomerCreate, CustomerCreditSummary, CustomerOut
from app.security import require_roles
from app.services.audit import record_audit_log

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> CustomerOut:
    customer = Customer(
        name=payload.name.strip(),
        city=payload.city.strip(),
        phone=payload.phone,
        gst_number=payload.gst_number,
        credit_limit_inr=payload.credit_limit_inr,
        notes=payload.notes,
    )
    db.add(customer)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="customer_created",
        entity_type="customer",
        entity_id=customer.id,
        details={"name": customer.name, "city": customer.city},
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.get("", response_model=list[CustomerOut])
def list_customers(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> list[CustomerOut]:
    customers = db.scalars(select(Customer).order_by(Customer.name)).all()
    return [CustomerOut.model_validate(c) for c in customers]


@router.get("/{customer_id}/credit-summary", response_model=CustomerCreditSummary)
def get_customer_credit_summary(
    customer_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager")),
) -> CustomerCreditSummary:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    total_orders = db.scalar(
        select(func.count(Order.id)).where(
            Order.customer_id == customer_id,
            Order.status != "cancelled",
        )
    ) or 0
    total_billed = Decimal(
        db.scalar(
            select(func.coalesce(func.sum(Order.total_amount_inr), 0)).where(
                Order.customer_id == customer_id,
                Order.status != "cancelled",
            )
        )
        or 0
    ).quantize(Decimal("0.01"))
    total_paid = Decimal(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(
                Payment.customer_id == customer_id
            )
        )
        or 0
    ).quantize(Decimal("0.01"))

    pending_balance = max(Decimal("0.00"), (total_billed - total_paid).quantize(Decimal("0.01")))
    limit_inr = Decimal(customer.credit_limit_inr).quantize(Decimal("0.01"))
    over_limit = limit_inr > 0 and pending_balance > limit_inr

    return CustomerCreditSummary(
        customer_id=customer.id,
        customer_name=customer.name,
        total_orders=total_orders,
        total_billed_inr=total_billed,
        total_paid_inr=total_paid,
        pending_balance_inr=pending_balance,
        credit_limit_inr=limit_inr,
        over_credit_limit=over_limit,
    )
