import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.modules.attestation import service
from app.modules.attestation.schemas import SessionCreate, SessionOut

router = APIRouter(tags=["attestation"])


@router.post(
    "/v1/tasks/{task_id}/capture-session", response_model=SessionOut, status_code=201
)
def open_capture_session(
    task_id: uuid.UUID,
    body: SessionCreate,
    worker_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> SessionOut:
    session = service.create_session(db, task_id, worker_id, body)
    db.commit()
    return SessionOut.model_validate(session)
