import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.core.errors import InvalidStateError, NotFoundError
from app.modules.proofs import service as proofs_service
from app.modules.proofs.models import Proof, ProofStatus
from app.modules.proofs.schemas import ProofOut
from app.modules.tasks.models import Task
from app.modules.users.models import UserRole
from app.modules.users.service import require_role
from app.modules.verification import service
from app.modules.verification.schemas import DecisionIn, ReviewAction

router = APIRouter(prefix="/v1/review", tags=["review"])


@router.get("/queue", response_model=list[ProofOut])
def review_queue(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[ProofOut]:
    require_role(db, user_id, UserRole.ADMIN)
    proofs = db.execute(
        select(Proof)
        .where(Proof.status == ProofStatus.IN_VALIDATION)
        .order_by(Proof.created_at)  # oldest first — review SLA is a KPI (blueprint §13)
        .limit(limit)
    ).scalars()
    return [ProofOut.from_proof(p, proofs_service.get_media(db, p.id)) for p in proofs]


@router.post("/proofs/{proof_id}/decision", response_model=ProofOut)
def decide_proof(
    proof_id: uuid.UUID,
    body: DecisionIn,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ProofOut:
    admin = require_role(db, user_id, UserRole.ADMIN)
    proof = proofs_service.get_proof(db, proof_id)
    if proof.status != ProofStatus.IN_VALIDATION:
        raise InvalidStateError(f"proof is not awaiting review (status={proof.status})")
    task = db.get(Task, proof.task_id)
    if task is None:
        raise NotFoundError("task not found")

    if body.action == ReviewAction.APPROVE:
        service.accept_proof(db, proof, task)
    elif body.action == ReviewAction.REJECT:
        service.reject_proof(db, proof, task)
    else:
        service.request_resubmit(db, proof, task)

    # Audit trail piggybacks on ai_checks until the validators module lands its own
    # validations table (staked review, consensus). Reassign to trigger JSONB update.
    proof.ai_checks = {
        **proof.ai_checks,
        "admin_review": {
            "action": body.action,
            "note": body.note,
            "admin_id": str(admin.id),
            "at": datetime.now(UTC).isoformat(),
        },
    }
    db.commit()
    return ProofOut.from_proof(proof, proofs_service.get_media(db, proof_id))
