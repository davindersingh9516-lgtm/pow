import uuid

from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.modules.users.models import User, UserRole


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("user not found")
    return user


def require_role(db: Session, user_id: uuid.UUID, role: UserRole) -> User:
    user = get_user(db, user_id)
    if user.role != role:
        raise ForbiddenError(f"requires role {role}")
    return user
