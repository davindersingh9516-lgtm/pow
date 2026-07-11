import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.core.errors import InvalidStateError, NotFoundError
from app.modules.proofs import service as proofs_service
from app.modules.proofs.models import Proof, ProofStatus
from app.modules.proofs.schemas import ProofOut
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus
from app.modules.users.models import UserRole
from app.modules.users.service import require_role
from app.modules.verification import service
from app.modules.verification.schemas import DecisionIn, ReviewAction

router = APIRouter(prefix="/v1/review", tags=["review"])


@router.get("/proofs")
def recent_proofs(
    limit: int = Query(default=100, ge=1, le=500),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Recent proofs across all tasks (ops/map view) — admin only."""
    require_role(db, user_id, UserRole.ADMIN)
    rows = db.execute(
        select(Proof, Task.title)
        .join(Task, Task.id == Proof.task_id)
        .order_by(Proof.created_at.desc())
        .limit(limit)
    ).all()
    out = []
    for proof, task_title in rows:
        base = ProofOut.from_proof(proof, proofs_service.get_media(db, proof.id)).model_dump(
            mode="json"
        )
        base["task_title"] = task_title
        out.append(base)
    return out


@router.get("/stats")
def ops_stats(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    """KPI snapshot for the ops dashboard — admin only (blueprint §13)."""
    require_role(db, user_id, UserRole.ADMIN)

    def count(stmt) -> int:
        return db.execute(stmt).scalar_one()

    proofs_by_status = dict(
        db.execute(select(Proof.status, func.count()).group_by(Proof.status)).all()
    )
    flagged = count(
        select(func.count())
        .select_from(Proof)
        .where(Proof.ai_checks["all_passed"].as_boolean().is_(False))
    )
    escrow_held_cents = count(
        select(func.coalesce(func.sum(Task.price_cents), 0)).where(
            Task.escrow_status == EscrowStatus.HELD
        )
    )
    return {
        "open_tasks": count(
            select(func.count()).select_from(Task).where(Task.status == TaskStatus.OPEN)
        ),
        "paid_tasks": count(
            select(func.count()).select_from(Task).where(Task.status == TaskStatus.PAID)
        ),
        "proofs_total": sum(proofs_by_status.values()),
        "proofs_in_validation": proofs_by_status.get(ProofStatus.IN_VALIDATION, 0),
        "proofs_accepted": proofs_by_status.get(ProofStatus.ACCEPTED, 0),
        "proofs_rejected": proofs_by_status.get(ProofStatus.REJECTED, 0),
        "proofs_flagged": flagged,
        "escrow_held_cents": escrow_held_cents,
    }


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
    # Row-lock before the status check: two concurrent decisions on the same proof
    # (double-approve race) must serialize, not both read IN_VALIDATION and both pay.
    proof = db.execute(
        select(Proof).where(Proof.id == proof_id).with_for_update()
    ).scalar_one_or_none()
    if proof is None:
        raise NotFoundError("proof not found")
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
