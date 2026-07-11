"""Verification pipeline (threat-model D5): pre-checks + routing.

Every check lands in proof.ai_checks under its own key so the admin fraud
dashboard can chart catch-rates per check from day one (blueprint §5.9).
"""

from datetime import UTC, datetime

from geoalchemy2.shape import to_shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import InvalidStateError
from app.modules.notifications import service as notifications_service
from app.modules.proofs.models import Proof, ProofMedia, ProofStatus
from app.modules.proofs.storage import get_storage
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus, VerificationTier
from app.modules.tasks.service import CLAIM_TTL
from app.modules.verification.ai_checks import get_vision_checker
from app.modules.wallet import service as wallet_service

# Typical consumer GPS accuracy, added to the task geofence so honest captures at the
# edge of the radius don't get flagged.
GPS_ACCURACY_BUFFER_M = 50


def _check_gps_within_radius(db: Session, proof: Proof, task: Task) -> bool:
    point = to_shape(proof.captured_gps)
    capture_geog = func.ST_GeogFromText(f"SRID=4326;POINT({point.x} {point.y})")
    return db.execute(
        select(
            func.ST_DWithin(
                Task.location, capture_geog, Task.radius_m + GPS_ACCURACY_BUFFER_M
            )
        ).where(Task.id == task.id)
    ).scalar_one()


def _check_duplicate_media(db: Session, proof: Proof, media: list[ProofMedia]) -> bool:
    return (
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


def _check_impossible_travel(db: Session, proof: Proof) -> dict:
    """GPS-history cross-check (threat-model.md T3) — this worker's implied travel
    speed since their last proof must be physically plausible. Substitutes for
    true cell/Wi-Fi sensor cross-checks, which need native mobile modules not
    present in this Expo app; uses only data we already store."""
    prior = db.execute(
        select(Proof)
        .where(Proof.worker_id == proof.worker_id, Proof.id != proof.id)
        .order_by(Proof.captured_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if prior is None:
        return {"checked": False, "impossible": False}

    prior_point = to_shape(prior.captured_gps)
    distance_m = db.execute(
        select(
            func.ST_Distance(
                Proof.captured_gps,
                func.ST_GeogFromText(f"SRID=4326;POINT({prior_point.x} {prior_point.y})"),
            )
        ).where(Proof.id == proof.id)
    ).scalar_one()

    elapsed_hours = abs((proof.captured_at - prior.captured_at).total_seconds()) / 3600
    if elapsed_hours > 0:
        speed_kmh = (distance_m / 1000) / elapsed_hours
    else:
        speed_kmh = float("inf") if distance_m > 0 else 0.0
    return {
        "checked": True,
        "distance_km": round(distance_m / 1000, 2),
        "elapsed_hours": round(elapsed_hours, 4),
        "implied_speed_kmh": None if speed_kmh == float("inf") else round(speed_kmh, 1),
        "impossible": speed_kmh > settings.max_plausible_travel_kmh,
    }


def _check_vision(task: Task, media: list[ProofMedia]) -> dict:
    """D5 genAI-detection + vision-LLM task-match, one model call. Fails CLOSED
    (flags for review) on any error — a misconfigured/unreachable checker must
    never silently pass a proof, and must never crash the submission request."""
    checker = get_vision_checker()
    if not media:
        return {
            "provider": checker.provider,
            "looks_genuine": False,
            "matches_task": False,
            "error": "no media",
        }
    primary = media[0]
    ext = primary.storage_key.rsplit(".", 1)[-1] if "." in primary.storage_key else "jpg"
    try:
        image_bytes = get_storage().read(primary.storage_key)
    except (OSError, ValueError):
        if checker.provider == "dev-stub":
            image_bytes = b""  # dev-stub never inspects bytes — safe to proceed
        else:
            return {
                "provider": checker.provider,
                "looks_genuine": False,
                "matches_task": False,
                "error": "media not found in storage",
            }
    try:
        brief = task.instructions.get("text", "") if isinstance(task.instructions, dict) else ""
        return checker.check(image_bytes, ext, task.title, brief)
    except Exception as exc:  # noqa: BLE001 — any checker failure must flag, never crash or pass
        return {
            "provider": checker.provider,
            "looks_genuine": False,
            "matches_task": False,
            "error": f"vision check failed: {exc}",
        }


def _flag_reasons(checks: dict) -> list[str]:
    """Human-readable summary of every failed check — the review queue and the
    fraud-catch demo act render this directly instead of raw booleans (blueprint §5.9)."""
    reasons = []
    if not checks["gps_within_radius"]:
        reasons.append("Capture location is outside the task's geofence")
    if checks["media_count"] == 0:
        reasons.append("No media attached to this proof")
    if checks["duplicate_media"]:
        reasons.append("Media matches a photo already submitted on another proof")
    if not checks["attestation_valid"]:
        reasons.append("Device attestation did not pass")
    travel = checks["travel"]
    if travel["impossible"]:
        reasons.append(
            f"Implied travel speed since the worker's last proof was "
            f"{travel['implied_speed_kmh']} km/h — physically impossible"
        )
    vision = checks["vision"]
    if vision.get("looks_genuine") is not True:
        reasons.append(
            vision.get("reasoning") or "Vision check: image does not look like a genuine capture"
        )
    elif vision.get("matches_task") is not True:
        reasons.append(
            vision.get("reasoning") or "Vision check: image doesn't match the task instructions"
        )
    return reasons


def run_prechecks(db: Session, proof: Proof, task: Task) -> dict:
    media = list(
        db.execute(select(ProofMedia).where(ProofMedia.proof_id == proof.id)).scalars()
    )
    vision = _check_vision(task, media)

    checks = {
        "gps_within_radius": bool(_check_gps_within_radius(db, proof, task)),
        "media_count": len(media),
        "duplicate_media": _check_duplicate_media(db, proof, media),
        "attestation_valid": proof.attestation_verdict.get("valid") is True,
        "travel": _check_impossible_travel(db, proof),
        "vision": vision,
    }
    checks["all_passed"] = (
        checks["gps_within_radius"]
        and not checks["duplicate_media"]
        and len(media) > 0
        and checks["attestation_valid"]
        and not checks["travel"]["impossible"]
        and vision.get("looks_genuine") is True
        and vision.get("matches_task") is True
    )
    checks["flag_reasons"] = [] if checks["all_passed"] else _flag_reasons(checks)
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
