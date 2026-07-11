import uuid
from datetime import UTC, datetime

from geoalchemy2 import WKTElement
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import InvalidStateError, NotFoundError
from app.modules.attestation import service as attestation_service
from app.modules.attestation.crypto import compute_payload_hash, verify_signature
from app.modules.attestation.models import SessionStatus
from app.modules.attestation.verifier import get_verifier
from app.modules.proofs.models import Proof, ProofMedia
from app.modules.proofs.schemas import ProofSubmit
from app.modules.proofs.storage import compute_sha256, get_storage, storage_key_for
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import AttestationStatus, Device, UserRole
from app.modules.users.service import require_role
from app.modules.verification import service as verification_service

# Blueprint §6: one retry — max 2 proofs per (task, worker).
MAX_PROOFS_PER_TASK = 2


def upload_media(kind: str, data: bytes) -> tuple[str, str]:
    """Stores raw capture bytes so D5's genAI-detection / vision-LLM checks have
    a real image to inspect, and returns (storage_key, sha256) — the sha256 the
    caller must fold into its D3 signed payload, matching what's now stored."""
    if len(data) > settings.media_max_bytes:
        raise InvalidStateError(f"media exceeds {settings.media_max_bytes} byte limit")
    sha = compute_sha256(data)
    key = storage_key_for(sha, kind)
    get_storage().save(key, data)
    return key, sha


def submit_proof(db: Session, task_id: uuid.UUID, worker_id: uuid.UUID, data: ProofSubmit) -> Proof:
    require_role(db, worker_id, UserRole.WORKER)
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    if task.status != TaskStatus.CLAIMED or task.claimed_by != worker_id:
        raise InvalidStateError("task is not claimed by you")
    now = datetime.now(UTC)
    if task.claim_expires_at is not None and task.claim_expires_at < now:
        # The relist job (Celery beat, upcoming) frees expired claims; enforce on read too.
        raise InvalidStateError("claim expired")

    prior = db.execute(
        select(func.count())
        .select_from(Proof)
        .where(Proof.task_id == task_id, Proof.worker_id == worker_id)
    ).scalar_one()
    if prior >= MAX_PROOFS_PER_TASK:
        raise InvalidStateError("resubmission limit reached (one retry)")

    session = attestation_service.consume_session(
        db, data.capture_session_id, task_id, worker_id
    )
    device = db.get(Device, session.device_id)

    # D2 — device integrity, token bound to the session nonce.
    verdict = get_verifier(device.platform).verify(
        db, device, data.attestation_token, session.challenge_nonce
    )
    if not verdict["valid"]:
        device.attestation_status = AttestationStatus.FAILED
        session.status = SessionStatus.USED  # burn the nonce — no second try on it
        db.commit()  # security state must survive this rejected request
        raise InvalidStateError("device attestation failed")
    device.attestation_status = AttestationStatus.PASSED

    # D3 — recompute the canonical payload hash; any tampering of GPS, time, nonce or
    # media after signing shows up here.
    expected_hash = compute_payload_hash(
        session.challenge_nonce,
        data.captured_at,
        data.lat,
        data.lng,
        [m.sha256 for m in data.media],
    )
    if data.payload_hash != expected_hash:
        session.status = SessionStatus.USED  # burn — no retry on a tampered payload
        db.commit()
        raise InvalidStateError("payload hash mismatch (tampered submission)")
    if device.pubkey is None or not verify_signature(
        device.pubkey, data.payload_hash, data.payload_signature
    ):
        session.status = SessionStatus.USED  # burn — no retry on a bad signature
        db.commit()
        raise InvalidStateError("invalid payload signature")

    proof = Proof(
        task_id=task_id,
        worker_id=worker_id,
        device_id=device.id,
        captured_gps=WKTElement(f"POINT({data.lng} {data.lat})", srid=4326),
        captured_at=data.captured_at,
        challenge_nonce=session.challenge_nonce,
        payload_hash=data.payload_hash,
        payload_signature=data.payload_signature,
        attestation_verdict=verdict,  # server-produced, never client-supplied
    )
    db.add(proof)
    db.flush()
    storage = get_storage()
    for m in data.media:
        # Never trust the client's `storage_key` string — it's arbitrary input and,
        # unguarded, was a path-traversal / arbitrary-file-read vector (threat-model
        # D5/D9). Derive the real, content-addressed key from the claimed sha256 and
        # require the bytes to actually exist there (i.e. really uploaded via
        # POST /v1/media/upload) and match the claim — closes both the path escape
        # and the "invent a hash to dodge duplicate-media detection" gap.
        expected_key = storage_key_for(m.sha256, m.kind)
        if not storage.exists(expected_key):
            raise InvalidStateError(
                f"media not found — upload via POST /v1/media/upload first ({m.kind})"
            )
        if compute_sha256(storage.read(expected_key)) != m.sha256:
            raise InvalidStateError("stored media does not match claimed sha256")
        db.add(
            ProofMedia(
                proof_id=proof.id,
                kind=m.kind,
                storage_key=expected_key,
                sha256=m.sha256,
                phash=m.phash,
                captured_at=data.captured_at,
            )
        )
    session.status = SessionStatus.USED
    db.flush()

    task.status = TaskStatus.SUBMITTED
    verification_service.run_and_route(db, proof, task)
    return proof


def get_proof(db: Session, proof_id: uuid.UUID) -> Proof:
    proof = db.get(Proof, proof_id)
    if proof is None:
        raise NotFoundError("proof not found")
    return proof


def get_media(db: Session, proof_id: uuid.UUID) -> list[ProofMedia]:
    return list(
        db.execute(select(ProofMedia).where(ProofMedia.proof_id == proof_id)).scalars()
    )


def list_proofs_for_task(db: Session, task_id: uuid.UUID) -> list[Proof]:
    return list(
        db.execute(
            select(Proof).where(Proof.task_id == task_id).order_by(Proof.created_at)
        ).scalars()
    )
