import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError

from backend.main import app


def test_lifespan_calls_run_migrations_after_ensure_vector_extension_with_engine_from_get_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = object()
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr("backend.main.get_engine", lambda: sentinel)
    monkeypatch.setattr(
        "backend.main.ensure_vector_extension", lambda engine: calls.append(("ext", engine))
    )
    monkeypatch.setattr(
        "backend.main.run_migrations",
        lambda engine: calls.append(("migrate", engine)),
        raising=False,
    )

    with TestClient(app):
        pass

    assert calls == [("ext", sentinel), ("migrate", sentinel)]


def test_app_starts_and_logs_warning_when_database_unreachable_during_migrations(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def boom(engine: Engine) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr("backend.main.get_engine", lambda: object())
    monkeypatch.setattr("backend.main.ensure_vector_extension", lambda engine: None)
    monkeypatch.setattr("backend.main.run_migrations", boom, raising=False)

    with caplog.at_level(logging.WARNING, logger="backend.main"), TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert any(r.levelno == logging.WARNING and r.name == "backend.main" for r in caplog.records)


def test_non_connection_errors_during_migrations_stop_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(engine: Engine) -> None:
        raise ProgrammingError("ALTER TABLE", {}, Exception("syntax error"))

    monkeypatch.setattr("backend.main.get_engine", lambda: object())
    monkeypatch.setattr("backend.main.ensure_vector_extension", lambda engine: None)
    monkeypatch.setattr("backend.main.run_migrations", broken, raising=False)

    with pytest.raises(ProgrammingError), TestClient(app):
        pass


def test_arbitrary_errors_during_migrations_stop_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(engine: Any) -> None:
        raise RuntimeError("migration script is broken")

    monkeypatch.setattr("backend.main.get_engine", lambda: object())
    monkeypatch.setattr("backend.main.ensure_vector_extension", lambda engine: None)
    monkeypatch.setattr("backend.main.run_migrations", broken, raising=False)

    with pytest.raises(RuntimeError, match="migration script is broken"), TestClient(app):
        pass
