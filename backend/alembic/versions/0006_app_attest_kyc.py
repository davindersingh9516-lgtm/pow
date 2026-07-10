"""D2: App Attest device columns; D8: KYC records

Revision ID: 0006_app_attest_kyc
Revises: 0005_disputes_safety
Create Date: 2026-07-10

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_app_attest_kyc"
down_revision: str | None = "0005_disputes_safety"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("app_attest_key_id", sa.String(64)))
    op.add_column("devices", sa.Column("app_attest_pubkey_der", sa.Text()))
    op.add_column("devices", sa.Column("app_attest_counter", sa.BigInteger()))

    op.create_table(
        "kyc_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("id_document_type", sa.String(50), nullable=False),
        sa.Column("id_document_reference", sa.String(100), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("kyc_records")
    op.drop_column("devices", "app_attest_counter")
    op.drop_column("devices", "app_attest_pubkey_der")
    op.drop_column("devices", "app_attest_key_id")
