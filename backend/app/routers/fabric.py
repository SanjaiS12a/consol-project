"""Fabric inventory, consumption, and monthly scrap tracking routes."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FabricStock, User
from app.schemas import FabricStockCreate, FabricStockOut, FabricUsageLog
from app.security import require_roles
from app.services.audit import record_audit_log
from app.services.operations import apply_fabric_usage_op, serialize_fabric

router = APIRouter(prefix="/fabric", tags=["Fabric & Inventory"])


@router.post("", response_model=FabricStockOut, status_code=status.HTTP_201_CREATED)
def create_fabric_lot(
    payload: FabricStockCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> FabricStockOut:
    stock = FabricStock(
        fabric_type=payload.fabric_type.strip(),
        color=payload.color.strip(),
        gsm=payload.gsm,
        available_kg=payload.available_kg,
        reorder_threshold_kg=payload.reorder_threshold_kg,
    )
    db.add(stock)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="fabric_lot_created",
        entity_type="fabric_stock",
        entity_id=stock.id,
        details={"fabric_type": stock.fabric_type, "color": stock.color, "gsm": stock.gsm},
    )
    db.commit()
    db.refresh(stock)
    return serialize_fabric(stock)


@router.get("", response_model=list[FabricStockOut])
def list_fabric_stock(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> list[FabricStockOut]:
    lots = db.scalars(select(FabricStock).order_by(FabricStock.id)).all()
    return [serialize_fabric(lot) for lot in lots]


@router.post("/{fabric_id}/usage", response_model=FabricStockOut)
def log_fabric_usage(
    fabric_id: int,
    payload: FabricUsageLog,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> FabricStockOut:
    stock_out, was_duplicate = apply_fabric_usage_op(
        db,
        fabric_id=fabric_id,
        payload=payload,
        actor=current_user,
    )
    if was_duplicate:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return stock_out
