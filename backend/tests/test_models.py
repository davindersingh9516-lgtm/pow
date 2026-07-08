from app.core import models_registry  # noqa: F401
from app.core.db import Base
from app.modules.tasks.models import TaskStatus


def test_core_tables_registered() -> None:
    expected = {"users", "devices", "tasks", "proofs", "proof_media"}
    assert expected <= set(Base.metadata.tables)


def test_replay_rejection_is_schema_level() -> None:
    # payload_hash UNIQUE is defense T4 (replay) — a schema regression here is a fraud hole.
    assert Base.metadata.tables["proofs"].columns["payload_hash"].unique


def test_task_lifecycle_covers_blueprint_states() -> None:
    values = {m.value for m in TaskStatus}
    assert {"open", "claimed", "submitted", "disputed", "expired", "cancelled"} <= values
