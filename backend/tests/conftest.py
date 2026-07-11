"""Integration-test DB: a throwaway `porw_test` database on the dev/CI Postgres.

Requires a running PostGIS (docker compose up -d). Schema comes from Base.metadata
(drop_all + create_all per session) — migration fidelity is covered separately by
running `alembic upgrade head` against the dev DB.
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core import models_registry  # noqa: F401
from app.core.config import settings
from app.core.db import Base, get_db
from app.main import app

TEST_DB_NAME = "porw_test"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"  # trio isn't installed; pin the anyio plugin to asyncio


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    admin = create_engine(settings.database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("select 1 from pg_database where datname = :n"), {"n": TEST_DB_NAME}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    admin.dispose()

    url = settings.database_url.rsplit("/", 1)[0] + "/" + TEST_DB_NAME
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db(test_engine: Engine) -> Generator[Session, None, None]:
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    # AUTOCOMMIT + a short lock_timeout on its own connection: the TRUNCATE must
    # never sit behind a lingering transaction from a previous test — if it would,
    # fail fast with a clear Postgres error instead of hanging for minutes (this is
    # what made the suite flaky: some routes, e.g. the attestation-failure path in
    # proofs/service.py, call db.commit() mid-request, which can otherwise leave a
    # transaction open on this session's connection past the test's end).
    with test_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("SET lock_timeout = '5s'"))
        conn.execute(text(f"TRUNCATE {tables} CASCADE"))

    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        # Always end this test's transaction before the connection returns to the
        # pool, so the NEXT test's TRUNCATE never contends with it.
        session.rollback()
        session.close()


@pytest.fixture()
def client(db: Session) -> Generator[TestClient, None, None]:
    def _override() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = _override
    yield TestClient(app)
    app.dependency_overrides.clear()
