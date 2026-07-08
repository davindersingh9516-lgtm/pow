import uuid
from datetime import UTC, datetime, timedelta

from geoalchemy2 import WKTElement
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, InvalidStateError, NotFoundError
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus
from app.modules.tasks.schemas import TaskCreate
from app.modules.users.models import User, UserRole
from app.modules.wallet import service as wallet_service

# Single-claim lock timeout (blueprint §6): an unfinished claim auto-expires and the
# task relists, so a no-show worker can't sit on a task.
CLAIM_TTL = timedelta(minutes=30)


def _get_task(db: Session, task_id: uuid.UUID) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    return task


def _require_role(db: Session, user_id: uuid.UUID, role: UserRole) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("user not found")
    if user.role != role:
        raise ForbiddenError(f"requires role {role}")
    return user


def create_task(db: Session, poster_id: uuid.UUID, data: TaskCreate) -> Task:
    _require_role(db, poster_id, UserRole.POSTER)
    task = Task(
        poster_id=poster_id,
        category=data.category,
        title=data.title,
        instructions=data.instructions,
        location=WKTElement(f"POINT({data.lng} {data.lat})", srid=4326),
        radius_m=data.radius_m,
        price_cents=data.price_cents,
        currency=data.currency,
        tier=data.tier,
    )
    db.add(task)
    db.flush()
    return task


def publish_task(db: Session, task_id: uuid.UUID, poster_id: uuid.UUID) -> Task:
    task = _get_task(db, task_id)
    if task.poster_id != poster_id:
        raise ForbiddenError("not your task")
    if task.status != TaskStatus.DRAFT:
        raise InvalidStateError(f"only draft tasks can be published (status={task.status})")
    # Escrow-before-open (docs/payout-rails.md §2): a task is never visible to workers
    # unless the money to pay them is already held.
    wallet_service.hold_escrow(db, task)
    task.status = TaskStatus.OPEN
    task.escrow_status = EscrowStatus.HELD
    db.flush()
    return task


def claim_task(db: Session, task_id: uuid.UUID, worker_id: uuid.UUID) -> Task:
    _require_role(db, worker_id, UserRole.WORKER)
    task = _get_task(db, task_id)
    if task.poster_id == worker_id:
        raise ForbiddenError("posters cannot claim their own tasks")

    now = datetime.now(UTC)
    # Atomic compare-and-set: of N concurrent claimers, exactly one matches status=OPEN
    # (blueprint §6 claim contention). Losers get 0 rows back.
    claimed_id = db.execute(
        update(Task)
        .where(Task.id == task_id, Task.status == TaskStatus.OPEN)
        .values(
            status=TaskStatus.CLAIMED,
            claimed_by=worker_id,
            claimed_at=now,
            claim_expires_at=now + CLAIM_TTL,
        )
        .returning(Task.id)
    ).scalar_one_or_none()
    if claimed_id is None:
        raise InvalidStateError(f"task not claimable (status={task.status})")
    db.refresh(task)
    return task


def get_task(db: Session, task_id: uuid.UUID) -> Task:
    return _get_task(db, task_id)


def list_tasks(db: Session, status: TaskStatus | None = None, limit: int = 50) -> list[Task]:
    stmt = select(Task).order_by(Task.created_at.desc()).limit(limit)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    return list(db.execute(stmt).scalars())
