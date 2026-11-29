import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.db import ensure_vector_extension, get_engine
from backend.main import app

_COUNT = text("SELECT count(*) FROM pg_extension WHERE extname = 'vector'")


@pytest.mark.integration
def test_ensure_vector_extension_is_idempotent() -> None:
    engine = get_engine()

    ensure_vector_extension(engine)
    ensure_vector_extension(engine)

    with engine.connect() as conn:
        assert conn.execute(_COUNT).scalar_one() == 1


@pytest.mark.integration
@pytest.mark.usefixtures("no_migrations")
def test_app_startup_enables_vector_extension(monkeypatch: pytest.MonkeyPatch) -> None:
    app.dependency_overrides.clear()
    received: list[Engine] = []

    def spy(engine: Engine) -> None:
        received.append(engine)
        ensure_vector_extension(engine)

    monkeypatch.setattr("backend.main.ensure_vector_extension", spy)

    with TestClient(app):
        pass

    assert len(received) == 1
    assert received[0] is get_engine() or received[0].url == get_engine().url

    with get_engine().connect() as conn:
        assert conn.execute(_COUNT).scalar_one() == 1
