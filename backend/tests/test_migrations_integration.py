import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from migration_helpers import resolve_run_migrations
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from backend.db import get_engine
from backend.main import app

BACKEND_DIR = Path(__file__).resolve().parent.parent
_SHA_PREFIX = "test-t011-"

pytestmark = pytest.mark.integration


@pytest.fixture
def engine() -> Iterator[Engine]:
    resolve_run_migrations()(get_engine())
    yield get_engine()
    with get_engine().begin() as conn:  # remove anything a test inserted
        conn.execute(
            text("DELETE FROM documents WHERE content_sha256 LIKE :p"), {"p": _SHA_PREFIX + "%"}
        )


def _alembic(*args: str, database_url: str | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if database_url is not None:
        env["DATABASE_URL"] = database_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _insert(engine: Engine, sha: str) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO documents"
                " (filename, content_type, size_bytes, content_sha256, content)"
                " VALUES ('a.txt', 'text/plain', 3, :sha, 'abc') RETURNING id"
            ),
            {"sha": sha},
        ).scalar_one()


def test_run_migrations_creates_documents_table_with_expected_columns(engine: Engine) -> None:
    columns = {c["name"]: c for c in inspect(engine).get_columns("documents")}

    assert set(columns) == {
        "id",
        "filename",
        "content_type",
        "size_bytes",
        "content_sha256",
        "content",
        "uploaded_at",
    }
    assert all(not c["nullable"] for c in columns.values())
    assert str(columns["id"]["type"]).upper() == "INTEGER"
    assert str(columns["size_bytes"]["type"]).upper() == "INTEGER"
    assert str(columns["content"]["type"]).upper() == "TEXT"
    assert "TIMESTAMP" in str(columns["uploaded_at"]["type"]).upper()
    assert columns["uploaded_at"]["type"].timezone
    assert inspect(engine).get_pk_constraint("documents")["constrained_columns"] == ["id"]


def test_documents_content_sha256_is_unique_in_database(engine: Engine) -> None:
    sha = _SHA_PREFIX + "unique"
    _insert(engine, sha)

    with pytest.raises(IntegrityError):
        _insert(engine, sha)


def test_documents_uploaded_at_defaults_to_current_time_and_id_is_generated(
    engine: Engine,
) -> None:
    doc_id = _insert(engine, _SHA_PREFIX + "default")

    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT id, uploaded_at, uploaded_at BETWEEN now() - interval '1 minute'"
                " AND now() + interval '1 minute' FROM documents WHERE id = :id"
            ),
            {"id": doc_id},
        ).one()
    assert row[0] == doc_id
    assert row[1].tzinfo is not None
    assert row[2] is True


def test_running_migrations_twice_is_a_noop(engine: Engine) -> None:
    run_migrations = resolve_run_migrations()
    with engine.connect() as conn:
        before = conn.execute(text("SELECT version_num FROM alembic_version")).all()

    run_migrations(engine)
    run_migrations(engine)

    with engine.connect() as conn:
        after = conn.execute(text("SELECT version_num FROM alembic_version")).all()
    assert len(before) == 1
    assert after == before
    assert inspect(engine).has_table("documents")


def test_cli_upgrade_head_succeeds_and_second_run_is_noop(engine: Engine) -> None:
    first = _alembic("upgrade", "head")
    second = _alembic("upgrade", "head")

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert "Running upgrade" not in second.stderr + second.stdout


def test_alembic_check_reports_no_difference_between_model_and_schema(engine: Engine) -> None:
    result = _alembic("check")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "No new upgrade operations detected" in result.stdout + result.stderr


def test_alembic_ini_does_not_hardcode_a_database_url() -> None:
    ini = (BACKEND_DIR / "alembic.ini").read_text(encoding="utf-8")
    active = [
        line
        for line in ini.splitlines()
        if line.strip().startswith("sqlalchemy.url") and not line.strip().startswith(("#", ";"))
    ]

    assert "postgresql" not in "\n".join(active)
    assert "://" not in "\n".join(active)


def test_alembic_cli_takes_database_url_from_app_settings(engine: Engine) -> None:
    good = _alembic("current")
    bad = _alembic("current", database_url="postgresql+psycopg://app:app@127.0.0.1:1/app")

    assert good.returncode == 0, good.stderr
    assert bad.returncode != 0
    assert "127.0.0.1" in bad.stderr or "connect" in bad.stderr.lower()


def test_app_startup_runs_migrations_against_real_database() -> None:
    app.dependency_overrides.clear()

    with TestClient(app) as client:
        response = client.get("/api/health/db")

    assert response.status_code == 200
    assert inspect(get_engine()).has_table("documents")
