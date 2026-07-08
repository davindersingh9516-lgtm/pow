import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import InsufficientFundsError, InvalidStateError
from app.modules.tasks.models import VerificationTier
from app.modules.users.models import UserRole
from app.modules.wallet import service
from app.modules.wallet.models import AccountKind, LedgerEntry, TxnKind
from tests.factories import make_task, make_user


def test_deposit_credits_available(db: Session) -> None:
    user = make_user(db, UserRole.POSTER)
    service.deposit(db, user.id, 10_000)
    available = service.get_or_create_account(db, AccountKind.AVAILABLE, user_id=user.id)
    external = service.get_or_create_account(db, AccountKind.EXTERNAL)
    assert service.balance(db, available) == 10_000
    assert service.balance(db, external) == -10_000


def test_hold_escrow_requires_funds(db: Session) -> None:
    poster = make_user(db, UserRole.POSTER)
    task = make_task(db, poster, price_cents=300)
    with pytest.raises(InsufficientFundsError):
        service.hold_escrow(db, task)


def test_full_escrow_cycle_splits_by_tier(db: Session) -> None:
    poster = make_user(db, UserRole.POSTER)
    worker = make_user(db, UserRole.WORKER)
    service.deposit(db, poster.id, 1_000)

    task = make_task(db, poster, price_cents=300, tier=VerificationTier.SINGLE_VALIDATOR)
    service.hold_escrow(db, task)

    poster_available = service.get_or_create_account(db, AccountKind.AVAILABLE, user_id=poster.id)
    poster_escrow = service.get_or_create_account(db, AccountKind.ESCROW, user_id=poster.id)
    assert service.balance(db, poster_available) == 700
    assert service.balance(db, poster_escrow) == 300

    service.release_escrow(db, task, worker.id)
    worker_available = service.get_or_create_account(db, AccountKind.AVAILABLE, user_id=worker.id)
    platform = service.get_or_create_account(db, AccountKind.PLATFORM_REVENUE)
    # single_validator tier: worker 55%, platform 45% (docs/unit-economics.md §1)
    assert service.balance(db, worker_available) == 165
    assert service.balance(db, platform) == 135
    assert service.balance(db, poster_escrow) == 0


def test_refund_returns_escrow(db: Session) -> None:
    poster = make_user(db, UserRole.POSTER)
    service.deposit(db, poster.id, 500)
    task = make_task(db, poster, price_cents=500)
    service.hold_escrow(db, task)
    service.refund_escrow(db, task)
    available = service.get_or_create_account(db, AccountKind.AVAILABLE, user_id=poster.id)
    escrow = service.get_or_create_account(db, AccountKind.ESCROW, user_id=poster.id)
    assert service.balance(db, available) == 500
    assert service.balance(db, escrow) == 0


def test_unbalanced_txn_rejected(db: Session) -> None:
    user = make_user(db, UserRole.POSTER)
    account = service.get_or_create_account(db, AccountKind.AVAILABLE, user_id=user.id)
    with pytest.raises(InvalidStateError):
        service._post(db, TxnKind.DEPOSIT, [(account, 100)])


def test_ledger_always_sums_to_zero(db: Session) -> None:
    # The double-entry invariant over the WHOLE ledger, not just per-txn.
    poster = make_user(db, UserRole.POSTER)
    worker = make_user(db, UserRole.WORKER)
    service.deposit(db, poster.id, 1_000)
    task = make_task(db, poster, price_cents=999, tier=VerificationTier.CONSENSUS_2OF3)
    service.hold_escrow(db, task)
    service.release_escrow(db, task, worker.id)
    total = db.execute(select(func.coalesce(func.sum(LedgerEntry.amount_cents), 0))).scalar_one()
    assert total == 0
