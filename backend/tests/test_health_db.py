from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.main import app, db_is_reachable


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_db_returns_ok_when_database_reachable(client: TestClient) -> None:
    app.dependency_overrides[db_is_reachable] = lambda: True

    response = client.get("/api/health/db")

    assert response.status_code == 200
    assert response.json() == {"database": "ok"}


def test_health_db_returns_503_when_database_unreachable(client: TestClient) -> None:
    app.dependency_overrides[db_is_reachable] = lambda: False

    response = client.get("/api/health/db")

    assert response.status_code == 503
    assert response.json() == {"database": "unavailable"}


def test_health_db_response_is_a_pydantic_model_with_database_property() -> None:
    schema = app.openapi()
    operation = schema["paths"]["/api/health/db"]["get"]
    ok_schema = operation["responses"]["200"]["content"]["application/json"]["schema"]

    assert "$ref" in ok_schema
    name = ok_schema["$ref"].rsplit("/", 1)[-1]
    assert "database" in schema["components"]["schemas"][name]["properties"]


def test_health_does_not_touch_database(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("database must not be touched by /api/health")

    monkeypatch.setattr("backend.db.get_engine", boom)
    monkeypatch.setattr("backend.db.check_database", boom)
    monkeypatch.setattr("backend.main.get_engine", boom, raising=False)
    monkeypatch.setattr("backend.main.check_database", boom, raising=False)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
