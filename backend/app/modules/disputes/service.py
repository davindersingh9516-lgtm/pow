import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, InvalidStateError, NotFoundError
from app.modules.disputes.models import Dispute, DisputeStatus
from app.modules.notifications import service as notifications_service
from app.modules.proofs.models import Proof, ProofStatus
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus
from app.modules.wallet import service as wallet_service

# Poster dispute window after payout (blueprint §6); payout-rails aligns the worker
# withdrawal hold to this same window.
DISPUTE_WINDOW = timedelta(hours=72)


def dispute_fee_cents(price_cents: int) -> int:
    # 10% of task price, floor 50¢ — steep enough to deter spam, small enough not to
    # scare a legitimate complaint (tune with real dispute-rate data, blueprint §13).
    return max(50, price_cents // 10)


def open_dispute(db: Session, task_id: uuid.UUID, poster_id: uuid.UUID, reason: str) -> Dispute:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    if task.poster_id != poster_id:
        raise ForbiddenError("not your task")
    if task.status != TaskStatus.PAID:
        raise InvalidStateError(f"only paid tasks can be disputed (status={task.status})")
    now = datetime.now(UTC)
    if task.paid_at is None or now > task.paid_at + DISPUTE_WINDOW:
        raise InvalidStateError("dispute window (72h after payout) has closed")
    existing = db.execute(
        select(Dispute.id).where(
            Dispute.task_id == task_id, Dispute.status == DisputeStatus.OPEN
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise InvalidStateError("a dispute is already open for this task")
    proof = (
        db.execute(
            select(Proof)
            .where(Proof.task_id == task_id, Proof.status == ProofStatus.ACCEPTED)
            .order_by(Proof.created_at.desc())
        )
        .scalars()
        .first()
    )
    if proof is None:
        raise InvalidStateError("no accepted proof to dispute")

    fee = dispute_fee_cents(task.price_cents)
    wallet_service.dispute_fee_charge(db, poster_id, fee, task_id, currency=task.currency)
    task.status = TaskStatus.DISPUTED
    dispute = Dispute(
        task_id=task_id,
        proof_id=proof.id,
        opened_by=poster_id,
        reason=reason,
        fee_cents=fee,
    )
    db.add(dispute)
    db.flush()
    notifications_service.notify(
        db,
        proof.worker_id,
        "Proof disputed",
        f"The poster disputed “{task.title}”. An arbiter will re-review your proof.",
    )
    return dispute


def resolve_dispute(
    db: Session, dispute_id: uuid.UUID, admin_id: uuid.UUID, refund_poster: bool, note: str
) -> Dispute:
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise NotFoundError("dispute not found")
    if dispute.status != DisputeStatus.OPEN:
        raise InvalidStateError("dispute already resolved")
    task = db.get(Task, dispute.task_id)
    proof = db.get(Proof, dispute.proof_id)
    if task is None or proof is None:
        raise NotFoundError("dispute references missing task/proof")

    if refund_poster:
        wallet_service.dispute_refund(db, task, proof.worker_id)
        wallet_service.dispute_fee_refund(
            db, dispute.opened_by, dispute.fee_cents, task.id, currency=task.currency
        )
        proof.status = ProofStatus.REJECTED  # overturned on re-review
        task.status = TaskStatus.REJECTED
        task.escrow_status = EscrowStatus.REFUNDED
        dispute.status = DisputeStatus.RESOLVED_REFUNDED
        notifications_service.notify(
            db,
            proof.worker_id,
            "Payment reversed",
            f"The dispute on “{task.title}” was resolved against the proof.",
        )
    else:
        task.status = TaskStatus.PAID  # proof stands; fee stays with the platform
        dispute.status = DisputeStatus.RESOLVED_UPHELD
        notifications_service.notify(
            db,
            proof.worker_id,
            "Dispute dismissed",
            f"Your proof for “{task.title}” stands — payment is final.",
        )
    dispute.resolved_by = admin_id
    dispute.resolved_at = datetime.now(UTC)
    dispute.resolution_note = note
    db.flush()
    return dispute


def list_open(db: Session, limit: int = 50) -> list[Dispute]:
    return list(
        db.execute(
            select(Dispute)
            .where(Dispute.status == DisputeStatus.OPEN)
            .order_by(Dispute.created_at)  # oldest first — resolution SLA is a KPI
            .limit(limit)
        ).scalars()
    )
