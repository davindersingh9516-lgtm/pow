import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.db import get_db
from app.modules.notifications import service
from app.modules.users.models import DevicePlatform

router = APIRouter(prefix="/v1/notifications", tags=["notifications"])


class TokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=255)
    platform: DevicePlatform


@router.put("/token", status_code=204)
def register_push_token(
    body: TokenIn,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> None:
    service.register_token(db, user_id, body.token, body.platform)
    db.commit()
