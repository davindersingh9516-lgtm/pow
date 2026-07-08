import uuid
from datetime import UTC, datetime

from geoalchemy2 import WKTElement
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import InvalidStateError, NotFoundError
from app.modules.proofs.models import Proof, ProofMedia
from app.modules.proofs.schemas import ProofSubmit
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import Device, UserRole
from app.modules.users.service import require_role
from app.modules.verification import service as verification_service

# Blueprint §6: one retry — max 2 proofs per (task, worker).
MAX_PROOFS_PER_TASK = 2


def _get_or_create_device(db: Session, worker_id: uuid.UUID, data: ProofSubmit) -> Device:
    device = db.execute(
        select(Device).where(
            Device.user_id == worker_id,
            Device.fingerprint_sha256 == data.device_fingerprint,
        )
    ).scalar_one_or_none()
    if device is None:
        device = Device(
            user_id=worker_id,
            platform=data.device_platform,
            fingerprint_sha256=data.device_fingerprint,
        )
        db.add(device)
    device.last_seen_at = datetime.now(UTC)
    db.flush()
    return device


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

    replay = db.execute(
        select(Proof.id).where(Proof.payload_hash == data.payload_hash)
    ).scalar_one_or_none()
    if replay is not None:
        # Friendly pre-check; the UNIQUE constraint is the real backstop (threat-model T4).
        raise InvalidStateError("duplicate proof payload (replay rejected)")

    device = _get_or_create_device(db, worker_id, data)
    proof = Proof(
        task_id=task_id,
        worker_id=worker_id,
        device_id=device.id,
        captured_gps=WKTElement(f"POINT({data.lng} {data.lat})", srid=4326),
        captured_at=data.captured_at,
        challenge_nonce=data.challenge_nonce,
        payload_hash=data.payload_hash,
        payload_signature=data.payload_signature,
        attestation_verdict=data.attestation_verdict,
    )
    db.add(proof)
    db.flush()
    for m in data.media:
        db.add(
            ProofMedia(
                proof_id=proof.id,
                kind=m.kind,
                storage_key=m.storage_key,
                sha256=m.sha256,
                phash=m.phash,
                captured_at=m.captured_at or data.captured_at,
            )
        )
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
