import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.wallet.models import AccountKind, TxnKind


class DepositIn(BaseModel):
    amount_cents: int = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)


class WithdrawIn(BaseModel):
    amount_cents: int = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)


class BalanceOut(BaseModel):
    available_cents: int
    escrow_cents: int
    # available_cents minus recently-released escrow still inside the payout
    # hold window (threat-model D8) — this is what /wallet/withdraw will accept.
    withdrawable_cents: int
    currency: str


class TransactionOut(BaseModel):
    """One ledger entry on one of this user's accounts — signed (positive = credit,
    negative = debit) — powers the mobile wallet screen's activity list (blueprint §7)."""

    id: uuid.UUID
    kind: TxnKind
    account_kind: AccountKind
    amount_cents: int
    currency: str
    created_at: datetime
