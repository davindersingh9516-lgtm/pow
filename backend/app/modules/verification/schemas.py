import enum

from pydantic import BaseModel, Field


class ReviewAction(enum.StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
    RESUBMIT = "resubmit"


class DecisionIn(BaseModel):
    action: ReviewAction
    note: str = Field(default="", max_length=1000)
