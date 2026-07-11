import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_user_id
from app.core.config import settings
from app.core.db import get_db
from app.modules.wallet import service
from app.modules.wallet.models import AccountKind
from app.modules.wallet.schemas import BalanceOut, DepositIn, TransactionOut, WithdrawIn

router = APIRouter(prefix="/v1/wallet", tags=["wallet"])


def _balance_out(db: Session, user_id: uuid.UUID, currency: str) -> BalanceOut:
    available = service.get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=user_id, currency=currency
    )
    escrow = service.get_or_create_account(
        db, AccountKind.ESCROW, user_id=user_id, currency=currency
    )
    return BalanceOut(
        available_cents=service.balance(db, available),
        escrow_cents=service.balance(db, escrow),
        withdrawable_cents=service.withdrawable_balance(db, user_id, currency),
        currency=currency,
    )


@router.post("/deposit", response_model=BalanceOut)
def dev_deposit(
    body: DepositIn,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> BalanceOut:
    # DEV-ONLY faucet until poster billing rails (Stripe/Razorpay) ship —
    # docs/payout-rails.md §2. Hard-blocked outside the dev environment.
    if settings.app_env != "dev":
        raise HTTPException(status_code=403, detail="deposit faucet is dev-only")
    service.deposit(db, user_id, body.amount_cents, body.currency)
    db.commit()
    return _balance_out(db, user_id, body.currency)


@router.post("/withdraw", response_model=BalanceOut)
def withdraw(
    body: WithdrawIn,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> BalanceOut:
    # threat-model D8: KYC-gated, velocity-limited, payout-hold-respecting.
    service.withdraw(db, user_id, body.amount_cents, body.currency)
    db.commit()
    return _balance_out(db, user_id, body.currency)


@router.get("/balance", response_model=BalanceOut)
def get_balance(
    currency: str = "USD",
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> BalanceOut:
    return _balance_out(db, user_id, currency)


@router.get("/transactions", response_model=list[TransactionOut])
def get_transactions(
    limit: int = Query(default=20, ge=1, le=100),
    currency: str = "USD",
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[TransactionOut]:
    """Self-only — every user reads their own ledger activity (mobile wallet screen)."""
    return [
        TransactionOut.model_validate(row)
        for row in service.list_recent_entries(db, user_id, currency, limit)
    ]
