"""Verification pipeline v0 (threat-model D5): deterministic pre-checks + routing.

GenAI-image detection, vision-LLM task-match scoring and challenge-nonce validation are
Phase-1 follow-ups — each new check lands in proof.ai_checks under its own key so the
admin fraud dashboard can chart catch-rates per check from day one.
"""

from datetime import UTC, datetime

from geoalchemy2.shape import to_shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import InvalidStateError
from app.modules.notifications import service as notifications_service
from app.modules.proofs.models import Proof, ProofMedia, ProofStatus
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus, VerificationTier
from app.modules.tasks.service import CLAIM_TTL
from app.modules.wallet import service as wallet_service

# Typical consumer GPS accuracy, added to the task geofence so honest captures at the
# edge of the radius don't get flagged.
GPS_ACCURACY_BUFFER_M = 50


def run_prechecks(db: Session, proof: Proof, task: Task) -> dict:
    point = to_shape(proof.captured_gps)
    capture_geog = func.ST_GeogFromText(f"SRID=4326;POINT({point.x} {point.y})")
    gps_ok = db.execute(
        select(
            func.ST_DWithin(
                Task.location, capture_geog, Task.radius_m + GPS_ACCURACY_BUFFER_M
            )
        ).where(Task.id == task.id)
    ).scalar_one()

    media = list(
        db.execute(select(ProofMedia).where(ProofMedia.proof_id == proof.id)).scalars()
    )
    duplicate_media = (
        db.execute(
            select(func.count())
            .select_from(ProofMedia)
            .where(
                ProofMedia.proof_id != proof.id,
                ProofMedia.phash.in_([m.phash for m in media])
                | ProofMedia.sha256.in_([m.sha256 for m in media]),
            )
        ).scalar_one()
        > 0
    )

    checks = {
        "gps_within_radius": bool(gps_ok),
        "media_count": len(media),
        "duplicate_media": duplicate_media,
        "attestation_valid": proof.attestation_verdict.get("valid") is True,
    }
    checks["all_passed"] = (
        checks["gps_within_radius"]
        and not duplicate_media
        and len(media) > 0
        and checks["attestation_valid"]
    )
    return checks


def run_and_route(db: Session, proof: Proof, task: Task) -> None:
    proof.ai_checks = run_prechecks(db, proof, task)
    if proof.ai_checks["all_passed"] and task.tier == VerificationTier.AI_ONLY:
        # Cheap tier auto-accepts on clean checks (docs/unit-economics.md §2); every
        # other tier — and anything flagged — goes to human review, never auto-reject.
        accept_proof(db, proof, task)
    else:
        proof.status = ProofStatus.IN_VALIDATION
        db.flush()


def accept_proof(db: Session, proof: Proof, task: Task) -> None:
    if proof.status in (ProofStatus.ACCEPTED, ProofStatus.REJECTED):
        raise InvalidStateError("proof already decided")
    wallet_service.release_escrow(db, task, proof.worker_id)
    proof.status = ProofStatus.ACCEPTED
    # PAID directly: payment is a synchronous ledger txn today. APPROVED becomes the
    # intermediate state when async payout rails ship.
    task.status = TaskStatus.PAID
    task.escrow_status = EscrowStatus.RELEASED
    task.paid_at = datetime.now(UTC)
    db.flush()
    notifications_service.notify(
        db,
        proof.worker_id,
        "Payment released 🎉",
        f"“{task.title}” verified — funds moved to your wallet.",
    )


def reject_proof(db: Session, proof: Proof, task: Task) -> None:
    if proof.status in (ProofStatus.ACCEPTED, ProofStatus.REJECTED):
        raise InvalidStateError("proof already decided")
    proof.status = ProofStatus.REJECTED
    # Relist: escrow stays HELD — the poster is still owed fulfilment, not a refund.
    task.status = TaskStatus.OPEN
    task.claimed_by = None
    task.claimed_at = None
    task.claim_expires_at = None
    db.flush()
    notifications_service.notify(
        db,
        proof.worker_id,
        "Proof rejected",
        f"“{task.title}” didn't pass review. The task has been relisted.",
    )


def request_resubmit(db: Session, proof: Proof, task: Task) -> None:
    if proof.status in (ProofStatus.ACCEPTED, ProofStatus.REJECTED):
        raise InvalidStateError("proof already decided")
    proof.status = ProofStatus.RESUBMIT_REQUESTED
    task.status = TaskStatus.CLAIMED
    task.claim_expires_at = datetime.now(UTC) + CLAIM_TTL
    db.flush()
    notifications_service.notify(
        db,
        proof.worker_id,
        "Retake requested",
        f"One more capture needed for “{task.title}” — you have 30 minutes.",
    )
