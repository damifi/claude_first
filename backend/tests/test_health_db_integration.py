import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.mark.integration
def test_health_db_ok_against_real_database() -> None:
    app.dependency_overrides.clear()

    response = TestClient(app).get("/api/health/db")

    assert response.status_code == 200
    assert response.json() == {"database": "ok"}
