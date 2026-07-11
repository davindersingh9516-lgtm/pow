import uuid
from datetime import UTC, datetime, timedelta

from geoalchemy2 import WKTElement
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, InvalidStateError, NotFoundError
from app.modules.notifications import service as notifications_service
from app.modules.tasks.models import EscrowStatus, Task, TaskStatus
from app.modules.tasks.schemas import TaskCreate
from app.modules.users.models import UserRole
from app.modules.users.service import require_role
from app.modules.wallet import service as wallet_service

# Single-claim lock timeout (blueprint §6): an unfinished claim auto-expires and the
# task relists, so a no-show worker can't sit on a task.
CLAIM_TTL = timedelta(minutes=30)


def _get_task(db: Session, task_id: uuid.UUID) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("task not found")
    return task


def create_task(db: Session, poster_id: uuid.UUID, data: TaskCreate) -> Task:
    require_role(db, poster_id, UserRole.POSTER)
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
    # Local import: safety imports tasks.models, so a top-level import would cycle.
    from app.modules.safety import service as safety_service
    from app.modules.safety.models import KybStatus

    task = _get_task(db, task_id)
    if task.poster_id != poster_id:
        raise ForbiddenError("not your task")
    if task.status != TaskStatus.DRAFT:
        raise InvalidStateError(f"only draft tasks can be published (status={task.status})")
    if (
        task.price_cents > safety_service.KYB_REQUIRED_ABOVE_CENTS
        and safety_service.kyb_status(db, poster_id) != KybStatus.VERIFIED
    ):
        raise ForbiddenError(
            "KYB verification required for tasks above "
            f"${safety_service.KYB_REQUIRED_ABOVE_CENTS / 100:.0f} — submit via /v1/safety/kyb"
        )
    # Escrow-before-open (docs/payout-rails.md §2): a task is never visible to workers
    # unless the money to pay them is already held.
    wallet_service.hold_escrow(db, task)
    task.status = TaskStatus.OPEN
    task.escrow_status = EscrowStatus.HELD
    db.flush()
    return task


def claim_task(db: Session, task_id: uuid.UUID, worker_id: uuid.UUID) -> Task:
    require_role(db, worker_id, UserRole.WORKER)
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


def cancel_task(db: Session, task_id: uuid.UUID, poster_id: uuid.UUID) -> Task:
    task = _get_task(db, task_id)
    if task.poster_id != poster_id:
        raise ForbiddenError("not your task")
    if task.status not in (TaskStatus.DRAFT, TaskStatus.OPEN):
        # Claimed/submitted work in flight goes through the dispute flow, not cancel.
        raise InvalidStateError(f"only draft/open tasks can be cancelled (status={task.status})")
    if task.escrow_status == EscrowStatus.HELD:
        wallet_service.refund_escrow(db, task)
        task.escrow_status = EscrowStatus.REFUNDED
    task.status = TaskStatus.CANCELLED
    db.flush()
    return task


def relist_expired_claims(db: Session) -> int:
    """Beat job body: no-show claims free the task for other workers (blueprint §6).

    Status-guarded per-row UPDATE (same CAS pattern as claim_task) — a submission or
    a fresh claim landing between the SELECT and this UPDATE must not be clobbered.
    """
    now = datetime.now(UTC)
    tasks = list(
        db.execute(
            select(Task).where(Task.status == TaskStatus.CLAIMED, Task.claim_expires_at < now)
        ).scalars()
    )
    relisted = 0
    for task in tasks:
        worker_id = task.claimed_by
        won_race = db.execute(
            update(Task)
            .where(Task.id == task.id, Task.status == TaskStatus.CLAIMED)
            .values(status=TaskStatus.OPEN, claimed_by=None, claimed_at=None, claim_expires_at=None)
            .returning(Task.id)
        ).scalar_one_or_none()
        if won_race is None:
            continue  # already claimed/submitted elsewhere between SELECT and UPDATE
        relisted += 1
        if worker_id is not None:
            notifications_service.notify(
                db,
                worker_id,
                "Claim expired",
                f"“{task.title}” went back to the feed — claim again if you're still nearby.",
            )
    db.flush()
    return relisted


def expire_open_tasks(db: Session) -> int:
    """Beat job body: open tasks past their deadline expire and refund the poster.

    Status-guarded UPDATE first — a claim landing between SELECT and UPDATE must win.
    """
    now = datetime.now(UTC)
    tasks = list(
        db.execute(
            select(Task).where(
                Task.status == TaskStatus.OPEN,
                Task.expires_at.is_not(None),
                Task.expires_at < now,
            )
        ).scalars()
    )
    expired = 0
    for task in tasks:
        won_race = db.execute(
            update(Task)
            .where(Task.id == task.id, Task.status == TaskStatus.OPEN)
            .values(status=TaskStatus.EXPIRED)
            .returning(Task.id)
        ).scalar_one_or_none()
        if won_race is None:
            continue  # claimed between SELECT and UPDATE — no longer open, leave it alone
        if task.escrow_status == EscrowStatus.HELD:
            wallet_service.refund_escrow(db, task)
            task.escrow_status = EscrowStatus.REFUNDED
        expired += 1
    db.flush()
    return expired


def get_task(db: Session, task_id: uuid.UUID) -> Task:
    return _get_task(db, task_id)


def list_tasks(db: Session, status: TaskStatus | None = None, limit: int = 50) -> list[Task]:
    stmt = select(Task).order_by(Task.created_at.desc()).limit(limit)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    return list(db.execute(stmt).scalars())
