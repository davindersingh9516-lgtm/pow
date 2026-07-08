import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.modules.tasks import service
from app.modules.tasks.models import TaskStatus
from app.modules.tasks.schemas import TaskCreate, TaskOut

router = APIRouter(prefix="/v1/tasks", tags=["tasks"])


@router.post("", response_model=TaskOut, status_code=201)
def create_task(
    body: TaskCreate,
    poster_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = service.create_task(db, poster_id, body)
    db.commit()
    return TaskOut.from_task(task)


@router.post("/{task_id}/publish", response_model=TaskOut)
def publish_task(
    task_id: uuid.UUID,
    poster_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = service.publish_task(db, task_id, poster_id)
    db.commit()
    return TaskOut.from_task(task)


@router.post("/{task_id}/claim", response_model=TaskOut)
def claim_task(
    task_id: uuid.UUID,
    worker_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = service.claim_task(db, task_id, worker_id)
    db.commit()
    return TaskOut.from_task(task)


@router.post("/{task_id}/cancel", response_model=TaskOut)
def cancel_task(
    task_id: uuid.UUID,
    poster_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = service.cancel_task(db, task_id, poster_id)
    db.commit()
    return TaskOut.from_task(task)


@router.get("", response_model=list[TaskOut])
def list_tasks(
    status: TaskStatus | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[TaskOut]:
    return [TaskOut.from_task(t) for t in service.list_tasks(db, status=status, limit=limit)]


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: uuid.UUID, db: Session = Depends(get_db)) -> TaskOut:
    return TaskOut.from_task(service.get_task(db, task_id))
