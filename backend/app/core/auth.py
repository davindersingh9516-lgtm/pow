import uuid
from typing import Annotated

from fastapi import Header, HTTPException

# DEV-ONLY identity: the caller asserts who they are via X-User-Id. This MUST be replaced
# by real auth (attested device session + token, threat-model D2) before anything
# internet-facing ships. Grep for get_current_user_id when doing that work.


def get_current_user_id(
    x_user_id: Annotated[uuid.UUID | None, Header()] = None,
) -> uuid.UUID:
    if x_user_id is None:
        raise HTTPException(status_code=401, detail="X-User-Id header required (dev auth)")
    return x_user_id
