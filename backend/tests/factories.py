"""Tiny ORM factories for integration tests."""

from geoalchemy2 import WKTElement
from sqlalchemy.orm import Session

from app.modules.tasks.models import Task, TaskCategory, VerificationTier
from app.modules.users.models import User, UserRole


def make_user(db: Session, role: UserRole, name: str = "test-user") -> User:
    user = User(role=role, display_name=name)
    db.add(user)
    db.flush()
    return user


def make_task(
    db: Session,
    poster: User,
    price_cents: int = 300,
    tier: VerificationTier = VerificationTier.SINGLE_VALIDATOR,
) -> Task:
    task = Task(
        poster_id=poster.id,
        category=TaskCategory.RETAIL_AUDIT,
        title="Shelf audit — test store",
        location=WKTElement("POINT(72.8777 19.0760)", srid=4326),  # Mumbai
        price_cents=price_cents,
        tier=tier,
    )
    db.add(task)
    db.flush()
    return task
