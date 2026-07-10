import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.errors import InvalidStateError, NotFoundError
from app.modules.attestation.models import CaptureSession, SessionStatus
from app.modules.attestation.schemas import SessionCreate
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import UserRole
from app.modules.users.service import bind_device, require_role

SESSION_TTL = timedelta(minutes=15)


def create_session(
    db: Session, task_id: uuid.UUID, worker_id: uuid.UUID, data: SessionCreate
) -> CaptureSession:
    require_role(db, worker_id, UserRole.WORKER)
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    if task.status != TaskStatus.CLAIMED or task.claimed_by != worker_id:
        raise InvalidStateError("task is not claimed by you")
    now = datetime.now(UTC)
    if task.claim_expires_at is not None and task.claim_expires_at < now:
        raise InvalidStateError("claim expired")

    device = bind_device(
        db, worker_id, data.device_fingerprint, data.device_platform, data.device_pubkey
    )
    # One live session per (task, worker): re-issuing supersedes older nonces so a
    # pre-generated capture against an old nonce can't be held in reserve.
    db.execute(
        update(CaptureSession)
        .where(
            CaptureSession.task_id == task_id,
            CaptureSession.worker_id == worker_id,
            CaptureSession.status == SessionStatus.ISSUED,
        )
        .values(status=SessionStatus.SUPERSEDED)
    )
    session = CaptureSession(
        task_id=task_id,
        worker_id=worker_id,
        device_id=device.id,
        challenge_nonce=secrets.token_hex(16),
        expires_at=now + SESSION_TTL,
    )
    db.add(session)
    db.flush()
    return session


def expire_stale_sessions(db: Session) -> int:
    """Beat job body: hygiene for issued-but-never-used sessions (enforced on-read too)."""
    result = db.execute(
        update(CaptureSession)
        .where(
            CaptureSession.status == SessionStatus.ISSUED,
            CaptureSession.expires_at < datetime.now(UTC),
        )
        .values(status=SessionStatus.EXPIRED)
    )
    return result.rowcount or 0


def consume_session(
    db: Session, session_id: uuid.UUID, task_id: uuid.UUID, worker_id: uuid.UUID
) -> CaptureSession:
    session = db.get(CaptureSession, session_id)
    if session is None:
        raise NotFoundError("capture session not found")
    if session.task_id != task_id or session.worker_id != worker_id:
        raise InvalidStateError("capture session does not match this task/worker")
    if session.status != SessionStatus.ISSUED:
        raise InvalidStateError(f"capture session not usable (status={session.status})")
    if session.expires_at < datetime.now(UTC):
        session.status = SessionStatus.EXPIRED
        db.flush()
        raise InvalidStateError("capture session expired")
    return session
