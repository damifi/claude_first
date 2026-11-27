import time

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend import db
from backend.config import Settings


def test_create_db_engine_uses_settings_url_without_connecting() -> None:
    url = "postgresql+psycopg://user:secret@127.0.0.1:1/somedb"
    engine = db.create_db_engine(Settings(database_url=url))
    # Port 1 refuses connections: merely building the engine must not raise.
    assert engine.url.render_as_string(hide_password=False) == url


def test_check_database_returns_false_for_unreachable_host_quickly() -> None:
    settings = Settings(database_url="postgresql+psycopg://app:app@127.0.0.1:1/app")
    engine = db.create_db_engine(settings)
    start = time.monotonic()
    assert db.check_database(engine) is False
    assert time.monotonic() - start < 5


def test_check_database_returns_true_for_working_engine() -> None:
    assert db.check_database(create_engine("sqlite://")) is True


def test_get_session_yields_session_and_closes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    # Seam: backend.db.get_engine must be looked up at call time inside get_session.
    monkeypatch.setattr(db, "get_engine", lambda: create_engine("sqlite://"))
    closed: list[Session] = []
    original_close = Session.close

    def spy_close(self: Session) -> None:
        closed.append(self)
        original_close(self)

    monkeypatch.setattr(Session, "close", spy_close)

    gen = db.get_session()
    session = next(gen)
    assert isinstance(session, Session)
    assert session.execute(text("SELECT 1")).scalar_one() == 1
    assert closed == []

    with pytest.raises(StopIteration):
        next(gen)
    assert closed == [session]


def test_integration_marker_is_registered(pytestconfig: pytest.Config) -> None:
    markers = pytestconfig.getini("markers")
    assert any(m.split(":")[0].strip() == "integration" for m in markers)
