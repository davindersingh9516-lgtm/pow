"""core tables: users, devices, tasks, proofs, proof_media

Revision ID: 0001_core
Revises:
Create Date: 2026-07-08

"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0001_core"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _geography_point() -> geoalchemy2.types.Geography:
    # spatial_index=False: GIST indexes are created explicitly below so they are
    # named and visible in this migration.
    return geoalchemy2.types.Geography(geometry_type="POINT", srid=4326, spatial_index=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("kyc_status", sa.String(32), nullable=False),
        sa.Column("phone", sa.String(20), unique=True),
        sa.Column("email", sa.String(255), unique=True),
        sa.Column("display_name", sa.String(100)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "devices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("fingerprint_sha256", sa.String(64), nullable=False),
        sa.Column("attestation_status", sa.String(32), nullable=False),
        sa.Column(
            "first_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "fingerprint_sha256"),
    )
    op.create_index("ix_devices_user_id", "devices", ["user_id"])
    op.create_index("ix_devices_fingerprint_sha256", "devices", ["fingerprint_sha256"])

    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("poster_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("instructions", JSONB, nullable=False),
        sa.Column("location", _geography_point(), nullable=False),
        sa.Column("radius_m", sa.Integer(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("tier", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("escrow_status", sa.String(32), nullable=False),
        sa.Column("claimed_by", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("claim_expires_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("price_cents > 0", name="ck_tasks_price_positive"),
    )
    op.create_index("ix_tasks_poster_id", "tasks", ["poster_id"])
    op.create_index("ix_tasks_status", "tasks", ["status"])
    op.create_index("ix_tasks_location", "tasks", ["location"], postgresql_using="gist")

    op.create_table(
        "proofs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("device_id", sa.Uuid(), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("captured_gps", _geography_point(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("challenge_nonce", sa.String(64), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("payload_signature", sa.Text(), nullable=False),
        sa.Column("attestation_verdict", JSONB, nullable=False),
        sa.Column("ai_checks", JSONB, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_proofs_task_id", "proofs", ["task_id"])
    op.create_index("ix_proofs_worker_id", "proofs", ["worker_id"])
    op.create_index("ix_proofs_status", "proofs", ["status"])
    op.create_index("ix_proofs_captured_gps", "proofs", ["captured_gps"], postgresql_using="gist")

    op.create_table(
        "proof_media",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("proof_id", sa.Uuid(), sa.ForeignKey("proofs.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("phash", sa.String(64), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_proof_media_proof_id", "proof_media", ["proof_id"])
    op.create_index("ix_proof_media_sha256", "proof_media", ["sha256"])
    op.create_index("ix_proof_media_phash", "proof_media", ["phash"])


def downgrade() -> None:
    op.drop_table("proof_media")
    op.drop_table("proofs")
    op.drop_table("tasks")
    op.drop_table("devices")
    op.drop_table("users")
