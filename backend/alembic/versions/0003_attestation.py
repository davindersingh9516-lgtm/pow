"""attestation: capture sessions + device pubkey

Revision ID: 0003_attestation
Revises: 0002_wallet
Create Date: 2026-07-08

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_attestation"
down_revision: str | None = "0002_wallet"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("pubkey", sa.Text()))

    op.create_table(
        "capture_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("device_id", sa.Uuid(), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("challenge_nonce", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_capture_sessions_task_id", "capture_sessions", ["task_id"])
    op.create_index("ix_capture_sessions_worker_id", "capture_sessions", ["worker_id"])
    op.create_index("ix_capture_sessions_status", "capture_sessions", ["status"])


def downgrade() -> None:
    op.drop_table("capture_sessions")
    op.drop_column("devices", "pubkey")
