import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ForbiddenError, InsufficientFundsError, InvalidStateError
from app.modules.tasks.models import Task, VerificationTier
from app.modules.users.models import KycStatus
from app.modules.users.service import get_user
from app.modules.wallet.models import (
    Account,
    AccountKind,
    LedgerEntry,
    LedgerTransaction,
    TxnKind,
)

# Worker share of task price per verification tier, in basis points — docs/unit-economics.md
# §1. Integer math on purpose: money must never touch a binary float (0.55 has no exact
# binary representation). The remainder (the take rate) stays with the platform.
TIER_WORKER_SHARE_BPS = {
    VerificationTier.AI_ONLY: 6000,
    VerificationTier.SINGLE_VALIDATOR: 5500,
    VerificationTier.CONSENSUS_2OF3: 5000,
}


def _worker_share_cents(price_cents: int, tier: VerificationTier) -> int:
    return price_cents * TIER_WORKER_SHARE_BPS[tier] // 10000


def get_or_create_account(
    db: Session,
    kind: AccountKind,
    user_id: uuid.UUID | None = None,
    currency: str = "USD",
) -> Account:
    acc = db.execute(
        select(Account).where(
            Account.user_id == user_id, Account.kind == kind, Account.currency == currency
        )
    ).scalar_one_or_none()
    if acc is None:
        acc = Account(user_id=user_id, kind=kind, currency=currency)
        db.add(acc)
        db.flush()
    return acc


def balance(db: Session, account: Account) -> int:
    return db.execute(
        select(func.coalesce(func.sum(LedgerEntry.amount_cents), 0)).where(
            LedgerEntry.account_id == account.id
        )
    ).scalar_one()


def _lock(db: Session, account: Account) -> None:
    # Row-lock the account so concurrent balance-check-then-move sequences serialize.
    db.execute(select(Account.id).where(Account.id == account.id).with_for_update())


def _post(
    db: Session,
    kind: TxnKind,
    entries: list[tuple[Account, int]],
    task_id: uuid.UUID | None = None,
) -> LedgerTransaction:
    if sum(amount for _, amount in entries) != 0:
        raise InvalidStateError("unbalanced ledger transaction")
    txn = LedgerTransaction(kind=kind, task_id=task_id)
    db.add(txn)
    db.flush()
    for account, amount in entries:
        db.add(LedgerEntry(txn_id=txn.id, account_id=account.id, amount_cents=amount))
    db.flush()
    return txn


def deposit(
    db: Session, user_id: uuid.UUID, amount_cents: int, currency: str = "USD"
) -> LedgerTransaction:
    if amount_cents <= 0:
        raise InvalidStateError("deposit must be positive")
    external = get_or_create_account(db, AccountKind.EXTERNAL, currency=currency)
    available = get_or_create_account(db, AccountKind.AVAILABLE, user_id=user_id, currency=currency)
    return _post(db, TxnKind.DEPOSIT, [(external, -amount_cents), (available, amount_cents)])


def hold_escrow(db: Session, task: Task) -> LedgerTransaction:
    available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=task.poster_id, currency=task.currency
    )
    escrow = get_or_create_account(
        db, AccountKind.ESCROW, user_id=task.poster_id, currency=task.currency
    )
    _lock(db, available)
    if balance(db, available) < task.price_cents:
        raise InsufficientFundsError("insufficient available funds to escrow this task")
    return _post(
        db,
        TxnKind.ESCROW_HOLD,
        [(available, -task.price_cents), (escrow, task.price_cents)],
        task_id=task.id,
    )


def release_escrow(db: Session, task: Task, worker_id: uuid.UUID) -> LedgerTransaction:
    escrow = get_or_create_account(
        db, AccountKind.ESCROW, user_id=task.poster_id, currency=task.currency
    )
    worker_available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=worker_id, currency=task.currency
    )
    platform = get_or_create_account(db, AccountKind.PLATFORM_REVENUE, currency=task.currency)
    _lock(db, escrow)
    # Worker gets the floor; the platform absorbs the rounding cent — conservation is exact.
    worker_cents = _worker_share_cents(task.price_cents, task.tier)
    platform_cents = task.price_cents - worker_cents
    txn = _post(
        db,
        TxnKind.ESCROW_RELEASE,
        [(escrow, -task.price_cents), (worker_available, worker_cents), (platform, platform_cents)],
        task_id=task.id,
    )
    # Record the exact split actually paid — a later dispute_refund reverses THIS,
    # never a fresh TIER_WORKER_SHARE_BPS recompute that could drift if the config
    # changes between payout and clawback.
    txn.meta = {"worker_id": str(worker_id), "worker_cents": worker_cents,
                "platform_cents": platform_cents}
    db.flush()
    return txn


def dispute_fee_charge(
    db: Session, poster_id: uuid.UUID, fee_cents: int, task_id: uuid.UUID, currency: str = "USD"
) -> LedgerTransaction:
    available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=poster_id, currency=currency
    )
    platform = get_or_create_account(db, AccountKind.PLATFORM_REVENUE, currency=currency)
    _lock(db, available)
    if balance(db, available) < fee_cents:
        raise InsufficientFundsError("insufficient funds for the dispute fee")
    return _post(
        db, TxnKind.DISPUTE_FEE, [(available, -fee_cents), (platform, fee_cents)], task_id=task_id
    )


def dispute_fee_refund(
    db: Session, poster_id: uuid.UUID, fee_cents: int, task_id: uuid.UUID, currency: str = "USD"
) -> LedgerTransaction:
    available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=poster_id, currency=currency
    )
    platform = get_or_create_account(db, AccountKind.PLATFORM_REVENUE, currency=currency)
    return _post(
        db,
        TxnKind.DISPUTE_FEE_REFUND,
        [(platform, -fee_cents), (available, fee_cents)],
        task_id=task_id,
    )


def dispute_refund(db: Session, task: Task, worker_id: uuid.UUID) -> LedgerTransaction:
    """Reverse a released payout after a lost dispute. Reads the exact split from the
    original ESCROW_RELEASE transaction's recorded meta (release_escrow) rather than
    recomputing via TIER_WORKER_SHARE_BPS, so a later tier-share config change can never
    desync the reversal from what was actually paid. The worker clawback can drive a
    dev-phase negative balance; production prevents that via the 72h payout hold aligned
    with the dispute window (docs/payout-rails.md)."""
    original = (
        db.execute(
            select(LedgerTransaction)
            .where(
                LedgerTransaction.task_id == task.id,
                LedgerTransaction.kind == TxnKind.ESCROW_RELEASE,
            )
            .order_by(LedgerTransaction.created_at.desc())
        )
        .scalars()
        .first()
    )
    if original is None or "worker_cents" not in original.meta:
        raise InvalidStateError("no recorded escrow-release to reverse for this task")
    worker_cents = original.meta["worker_cents"]
    platform_cents = original.meta["platform_cents"]

    worker_available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=worker_id, currency=task.currency
    )
    poster_available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=task.poster_id, currency=task.currency
    )
    platform = get_or_create_account(db, AccountKind.PLATFORM_REVENUE, currency=task.currency)
    _lock(db, worker_available)
    return _post(
        db,
        TxnKind.DISPUTE_REFUND,
        [
            (worker_available, -worker_cents),
            (platform, -platform_cents),
            (poster_available, task.price_cents),
        ],
        task_id=task.id,
    )


def held_recent_release_cents(db: Session, account: Account) -> int:
    """Sum of escrow-release credits into `account` within the payout hold window
    (docs/payout-rails.md, mirrors the 72h dispute window) — not yet withdrawable."""
    cutoff = datetime.now(UTC) - timedelta(hours=settings.payout_hold_hours)
    return db.execute(
        select(func.coalesce(func.sum(LedgerEntry.amount_cents), 0))
        .join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.txn_id)
        .where(
            LedgerEntry.account_id == account.id,
            LedgerTransaction.kind == TxnKind.ESCROW_RELEASE,
            LedgerEntry.amount_cents > 0,
            LedgerEntry.created_at > cutoff,
        )
    ).scalar_one()


def withdrawable_balance(db: Session, user_id: uuid.UUID, currency: str = "USD") -> int:
    account = get_or_create_account(db, AccountKind.AVAILABLE, user_id=user_id, currency=currency)
    return max(0, balance(db, account) - held_recent_release_cents(db, account))


def _velocity_used_last_24h(db: Session, account: Account) -> tuple[int, int]:
    """(withdrawal count, total cents withdrawn) by this account in the last 24h."""
    cutoff = datetime.now(UTC) - timedelta(hours=24)
    row = db.execute(
        select(func.count(), func.coalesce(func.sum(-LedgerEntry.amount_cents), 0))
        .join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.txn_id)
        .where(
            LedgerEntry.account_id == account.id,
            LedgerTransaction.kind == TxnKind.WITHDRAWAL,
            LedgerEntry.created_at > cutoff,
        )
    ).one()
    return row[0], row[1]


def withdraw(
    db: Session, user_id: uuid.UUID, amount_cents: int, currency: str = "USD"
) -> LedgerTransaction:
    """threat-model D8: KYC-gated, velocity-limited, hold-window-respecting payout."""
    if amount_cents < settings.withdrawal_min_cents:
        raise InvalidStateError(
            f"minimum withdrawal is {settings.withdrawal_min_cents} cents"
        )
    user = get_user(db, user_id)
    if user.kyc_status != KycStatus.VERIFIED:
        raise ForbiddenError(
            "KYC verification required before withdrawal — submit via /v1/users/kyc"
        )

    available = get_or_create_account(db, AccountKind.AVAILABLE, user_id=user_id, currency=currency)
    external = get_or_create_account(db, AccountKind.EXTERNAL, currency=currency)
    _lock(db, available)

    count_24h, cents_24h = _velocity_used_last_24h(db, available)
    if count_24h >= settings.withdrawal_max_count_per_24h:
        raise InvalidStateError(
            f"withdrawal velocity limit reached ({settings.withdrawal_max_count_per_24h}/24h)"
        )
    if cents_24h + amount_cents > settings.withdrawal_max_cents_per_24h:
        raise InvalidStateError(
            f"withdrawal amount limit reached ({settings.withdrawal_max_cents_per_24h} cents/24h)"
        )

    withdrawable = max(0, balance(db, available) - held_recent_release_cents(db, available))
    if amount_cents > withdrawable:
        raise InsufficientFundsError(
            f"insufficient withdrawable balance (available {withdrawable} cents — "
            f"recently released funds are held {settings.payout_hold_hours}h)"
        )
    return _post(
        db, TxnKind.WITHDRAWAL, [(available, -amount_cents), (external, amount_cents)]
    )


def list_recent_entries(
    db: Session, user_id: uuid.UUID, currency: str, limit: int
) -> list[dict]:
    """Recent ledger activity across all of this user's accounts (AVAILABLE + ESCROW) —
    powers the mobile wallet screen's activity list (blueprint §7, Phase 3.2)."""
    accounts = db.execute(
        select(Account.id, Account.kind).where(
            Account.user_id == user_id, Account.currency == currency
        )
    ).all()
    kind_by_account = {row.id: row.kind for row in accounts}
    if not kind_by_account:
        return []
    rows = db.execute(
        select(LedgerEntry, LedgerTransaction.kind, LedgerTransaction.created_at)
        .join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.txn_id)
        .where(LedgerEntry.account_id.in_(kind_by_account.keys()))
        .order_by(LedgerTransaction.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": entry.id,
            "kind": txn_kind,
            "account_kind": kind_by_account[entry.account_id],
            "amount_cents": entry.amount_cents,
            "currency": currency,
            "created_at": created_at,
        }
        for entry, txn_kind, created_at in rows
    ]


def refund_escrow(db: Session, task: Task) -> LedgerTransaction:
    escrow = get_or_create_account(
        db, AccountKind.ESCROW, user_id=task.poster_id, currency=task.currency
    )
    available = get_or_create_account(
        db, AccountKind.AVAILABLE, user_id=task.poster_id, currency=task.currency
    )
    _lock(db, escrow)
    return _post(
        db,
        TxnKind.ESCROW_REFUND,
        [(escrow, -task.price_cents), (available, task.price_cents)],
        task_id=task.id,
    )
