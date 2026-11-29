import logging
from types import TracebackType
from typing import Any, NoReturn

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError

from backend.db import ensure_vector_extension
from backend.main import app

pytestmark = pytest.mark.usefixtures("no_migrations")


class FakeConnection:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, statement: Any, *args: Any, **kwargs: Any) -> None:
        self.statements.append(str(statement))


class FakeBegin:
    def __init__(self, conn: FakeConnection, log: list[str]) -> None:
        self.conn = conn
        self.log = log

    def __enter__(self) -> FakeConnection:
        self.log.append("enter")
        return self.conn

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.log.append("exit")


class FakeEngine:
    def __init__(self) -> None:
        self.conn = FakeConnection()
        self.log: list[str] = []

    def begin(self) -> FakeBegin:
        return FakeBegin(self.conn, self.log)

    def connect(self) -> NoReturn:  # must not be used: DDL has to run in begin()
        raise AssertionError("use engine.begin(), not engine.connect()")


def test_ensure_vector_extension_runs_create_extension_in_a_transaction() -> None:
    engine = FakeEngine()

    ensure_vector_extension(engine)  # type: ignore[arg-type]

    assert len(engine.conn.statements) == 1
    assert "CREATE EXTENSION IF NOT EXISTS vector" in engine.conn.statements[0]
    assert engine.log == ["enter", "exit"]


def test_app_starts_and_logs_warning_when_database_unreachable_at_startup(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def boom(engine: Engine) -> None:
        raise OperationalError("SELECT 1", {}, Exception("boom"))

    monkeypatch.setattr("backend.main.get_engine", lambda: object())
    monkeypatch.setattr("backend.main.ensure_vector_extension", boom)

    with caplog.at_level(logging.WARNING, logger="backend.main"), TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert any(r.levelno == logging.WARNING and r.name == "backend.main" for r in caplog.records)


def test_lifespan_calls_ensure_vector_extension_with_engine_from_get_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = object()
    calls: list[object] = []
    monkeypatch.setattr("backend.main.get_engine", lambda: sentinel)
    monkeypatch.setattr("backend.main.ensure_vector_extension", calls.append)

    with TestClient(app):
        pass

    assert calls == [sentinel]


def test_non_connection_errors_during_startup_surface(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(engine: Engine) -> None:
        raise ProgrammingError("CREATE EXTENSION vector", {}, Exception("no such extension"))

    monkeypatch.setattr("backend.main.get_engine", lambda: object())
    monkeypatch.setattr("backend.main.ensure_vector_extension", broken)

    with pytest.raises(ProgrammingError), TestClient(app):
        pass
