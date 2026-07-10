import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.modules.disputes import service
from app.modules.disputes.schemas import (
    DisputeOpen,
    DisputeOut,
    DisputeOutcome,
    DisputeResolve,
)
from app.modules.users.models import UserRole
from app.modules.users.service import require_role

router = APIRouter(tags=["disputes"])


@router.post("/v1/tasks/{task_id}/dispute", response_model=DisputeOut, status_code=201)
def open_dispute(
    task_id: uuid.UUID,
    body: DisputeOpen,
    poster_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> DisputeOut:
    dispute = service.open_dispute(db, task_id, poster_id, body.reason)
    db.commit()
    return DisputeOut.model_validate(dispute)


@router.get("/v1/review/disputes", response_model=list[DisputeOut])
def list_open_disputes(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[DisputeOut]:
    require_role(db, user_id, UserRole.ADMIN)
    return [DisputeOut.model_validate(d) for d in service.list_open(db, limit)]


@router.post("/v1/review/disputes/{dispute_id}/resolve", response_model=DisputeOut)
def resolve_dispute(
    dispute_id: uuid.UUID,
    body: DisputeResolve,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> DisputeOut:
    admin = require_role(db, user_id, UserRole.ADMIN)
    dispute = service.resolve_dispute(
        db,
        dispute_id,
        admin.id,
        refund_poster=body.outcome == DisputeOutcome.REFUND_POSTER,
        note=body.note,
    )
    db.commit()
    return DisputeOut.model_validate(dispute)
