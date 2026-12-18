"""Offline batch sync endpoint for Flutter SQLite/Drift event queue."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    FabricUsageLog,
    OrderCreate,
    PaymentCreate,
    StageTapUpdate,
    SyncBatchRequest,
    SyncBatchResponse,
    SyncEventItem,
    SyncEventResult,
)
from app.security import require_roles
from app.services.operations import (
    apply_fabric_usage_op,
    apply_stage_tap_op,
    create_order_op,
    record_payment_op,
)

router = APIRouter(prefix="/sync", tags=["Offline Sync"])


def _dispatch_sync_event(db: Session, item: SyncEventItem, actor: User) -> tuple[dict, bool, str, int]:
    data = dict(item.payload)
    data["client_event_id"] = item.client_event_id

    if item.event_type == "create_order":
        if actor.role not in ("owner", "manager"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role cannot create orders.")
        out, dup = create_order_op(db, payload=OrderCreate.model_validate(data), actor=actor)
        return out.model_dump(mode="json"), dup, "order", out.id

    if item.event_type == "stage_tap":
        order_id = int(data.pop("order_id"))
        stage_name = str(data.pop("stage_name"))
        out, dup = apply_stage_tap_op(
            db,
            order_id=order_id,
            stage_name=stage_name,
            payload=StageTapUpdate.model_validate(data),
            actor=actor,
        )
        return out.model_dump(mode="json"), dup, "production_stage", out.id

    if item.event_type == "record_payment":
        if actor.role not in ("owner", "manager"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role cannot record payments.")
        out, dup = record_payment_op(db, payload=PaymentCreate.model_validate(data), actor=actor)
        return out.model_dump(mode="json"), dup, "payment", out.id

    if item.event_type == "fabric_usage":
        fabric_id = int(data.pop("fabric_id"))
        out, dup = apply_fabric_usage_op(
            db,
            fabric_id=fabric_id,
            payload=FabricUsageLog.model_validate(data),
            actor=actor,
        )
        return out.model_dump(mode="json"), dup, "fabric_stock", out.id

    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported sync event_type.")


@router.post("/events", response_model=SyncBatchResponse)
def sync_offline_events(
    batch: SyncBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> SyncBatchResponse:
    """Process queued mobile events idempotently using client_event_id."""
    results: list[SyncEventResult] = []
    applied = 0
    duplicates = 0
    failed = 0

    for item in batch.events:
        try:
            payload_out, was_dup, entity_type, entity_id = _dispatch_sync_event(db, item, current_user)
            if was_dup:
                duplicates += 1
                event_status = "duplicate_ignored"
            else:
                applied += 1
                event_status = "applied"
            results.append(
                SyncEventResult(
                    client_event_id=item.client_event_id,
                    event_type=item.event_type,
                    status=event_status,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    result=payload_out,
                )
            )
        except (HTTPException, ValidationError, KeyError, TypeError, ValueError) as exc:
            db.rollback()
            failed += 1
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            results.append(
                SyncEventResult(
                    client_event_id=item.client_event_id,
                    event_type=item.event_type,
                    status="failed",
                    error=str(detail),
                )
            )

    return SyncBatchResponse(
        total=len(batch.events),
        applied=applied,
        duplicates=duplicates,
        failed=failed,
        results=results,
    )
