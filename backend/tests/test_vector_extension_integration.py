import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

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
def test_app_startup_enables_vector_extension() -> None:
    app.dependency_overrides.clear()

    with TestClient(app):
        pass

    with get_engine().connect() as conn:
        assert conn.execute(_COUNT).scalar_one() == 1
