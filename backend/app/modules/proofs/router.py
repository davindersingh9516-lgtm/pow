import base64
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.core.errors import ForbiddenError, InvalidStateError, NotFoundError
from app.modules.proofs import service
from app.modules.proofs.schemas import MediaUploadIn, MediaUploadOut, ProofOut, ProofSubmit
from app.modules.tasks.models import Task
from app.modules.users.models import UserRole
from app.modules.users.service import get_user

router = APIRouter(tags=["proofs"])


@router.post("/v1/media/upload", response_model=MediaUploadOut, status_code=201)
def upload_media(
    body: MediaUploadIn,
    _worker_id: uuid.UUID = Depends(get_current_user_id),
) -> MediaUploadOut:
    try:
        data = base64.b64decode(body.data_b64, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise InvalidStateError("data_b64 is not valid base64") from exc
    key, sha = service.upload_media(body.kind, data)
    return MediaUploadOut(storage_key=key, sha256=sha)


@router.post("/v1/tasks/{task_id}/proof", response_model=ProofOut, status_code=201)
def submit_proof(
    task_id: uuid.UUID,
    body: ProofSubmit,
    worker_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ProofOut:
    proof = service.submit_proof(db, task_id, worker_id, body)
    db.commit()
    return ProofOut.from_proof(proof, service.get_media(db, proof.id))


@router.get("/v1/tasks/{task_id}/proofs", response_model=list[ProofOut])
def list_task_proofs(
    task_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[ProofOut]:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    user = get_user(db, user_id)
    if user.role != UserRole.ADMIN and user_id != task.poster_id:
        raise ForbiddenError("only the poster can list a task's proofs")
    return [
        ProofOut.from_proof(p, service.get_media(db, p.id))
        for p in service.list_proofs_for_task(db, task_id)
    ]


@router.get("/v1/proofs/{proof_id}", response_model=ProofOut)
def get_proof(
    proof_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ProofOut:
    proof = service.get_proof(db, proof_id)
    task = db.get(Task, proof.task_id)
    if task is None:
        raise NotFoundError("task not found")
    user = get_user(db, user_id)
    # Proof media may contain third-party PII — only the involved parties see it
    # (docs/privacy-baseline.md §6).
    if user.role != UserRole.ADMIN and user_id not in (proof.worker_id, task.poster_id):
        raise ForbiddenError("not a party to this proof")
    return ProofOut.from_proof(proof, service.get_media(db, proof_id))
