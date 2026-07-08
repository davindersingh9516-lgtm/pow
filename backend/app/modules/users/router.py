import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.core.errors import NotFoundError
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserOut

router = APIRouter(prefix="/v1/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db)) -> User:
    # Dev bootstrap: real signup arrives with device attestation + fingerprint binding
    # (threat-model D2) as part of the attested-capture work.
    user = User(
        role=body.role,
        display_name=body.display_name,
        phone=body.phone,
        email=body.email,
    )
    db.add(user)
    db.commit()
    return user


@router.get("/me", response_model=UserOut)
def me(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("user not found")
    return user
