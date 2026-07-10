import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.types import str_enum


class AccountKind(enum.StrEnum):
    # Per-user accounts.
    AVAILABLE = "available"
    ESCROW = "escrow"
    # System accounts (user_id NULL).
    PLATFORM_REVENUE = "platform_revenue"
    # Counterparty for money entering/leaving the platform — keeps every txn balanced.
    EXTERNAL = "external"


class TxnKind(enum.StrEnum):
    DEPOSIT = "deposit"
    ESCROW_HOLD = "escrow_hold"
    ESCROW_RELEASE = "escrow_release"
    ESCROW_REFUND = "escrow_refund"
    DISPUTE_FEE = "dispute_fee"
    DISPUTE_FEE_REFUND = "dispute_fee_refund"
    DISPUTE_REFUND = "dispute_refund"
    WITHDRAWAL = "withdrawal"


class Account(Base):
    __tablename__ = "wallet_accounts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "kind",
            "currency",
            name="uq_wallet_accounts_owner",
            # System accounts have user_id NULL — still exactly one per (kind, currency).
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[AccountKind] = mapped_column(str_enum(AccountKind))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LedgerTransaction(Base):
    """An atomic, balanced money movement — its entries always sum to zero (double-entry)."""

    __tablename__ = "ledger_transactions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[TxnKind] = mapped_column(str_enum(TxnKind))
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    txn_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_transactions.id"), index=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("wallet_accounts.id"), index=True)
    # Positive = credit, negative = debit. A balance is SUM(amount_cents) over an account —
    # never a stored/cached column, so the ledger can't drift from itself.
    amount_cents: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
