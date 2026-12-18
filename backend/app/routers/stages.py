"""Production stage tap routes (+50, +100, Done) across Cutting to Packing."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProductionStage, User
from app.schemas import StageNameType, StageOut, StageTapUpdate
from app.security import require_roles
from app.services.operations import apply_stage_tap_op

router = APIRouter(prefix="/orders/{order_id}/stages", tags=["Production Stages"])


@router.get("", response_model=list[StageOut])
def list_order_stages(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> list[StageOut]:
    stages = db.scalars(
        select(ProductionStage)
        .where(ProductionStage.order_id == order_id)
        .order_by(ProductionStage.stage_order)
    ).all()
    return [StageOut.model_validate(s) for s in stages]


@router.post("/{stage_name}/tap", response_model=StageOut)
def tap_stage_progress(
    order_id: int,
    stage_name: StageNameType,
    payload: StageTapUpdate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager", "stage_lead")),
) -> StageOut:
    stage_out, was_duplicate = apply_stage_tap_op(
        db,
        order_id=order_id,
        stage_name=stage_name,
        payload=payload,
        actor=current_user,
    )
    if was_duplicate:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return stage_out
