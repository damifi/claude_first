from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.db import get_session
from backend.documents import DocumentOut
from backend.main import app
from backend.models import Base


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)

    def override() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = override
    # No context manager: the lifespan (migrations against the real DB) must not run.
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def make(uploaded_at: datetime) -> DocumentOut:
    return DocumentOut(
        id=1,
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        uploaded_at=uploaded_at,
    )


def test_document_out_treats_naive_uploaded_at_as_utc() -> None:
    out = make(datetime(2026, 1, 2, 3, 4, 5))

    assert out.uploaded_at.utcoffset() == timedelta(0)
    assert out.uploaded_at.replace(tzinfo=None) == datetime(2026, 1, 2, 3, 4, 5)


def test_document_out_serializes_naive_uploaded_at_with_utc_offset() -> None:
    dumped = make(datetime(2026, 1, 2, 3, 4, 5)).model_dump_json()

    assert "2026-01-02T03:04:05" in dumped
    assert "+00:00" in dumped or "Z" in dumped


def test_document_out_keeps_aware_uploaded_at_unchanged() -> None:
    value = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=2)))

    out = make(value)

    assert out.uploaded_at == value
    assert out.uploaded_at.utcoffset() == timedelta(hours=2)


def test_document_out_keeps_aware_utc_uploaded_at_unchanged() -> None:
    value = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

    assert make(value).uploaded_at == value


def test_upload_response_has_timezone_on_uploaded_at(client: TestClient) -> None:
    response = client.post("/api/documents", files={"file": ("a.txt", b"hello", "text/plain")})

    assert response.status_code == 201
    parsed = datetime.fromisoformat(response.json()["uploaded_at"])
    assert parsed.utcoffset() == timedelta(0)


def test_list_response_has_timezone_on_uploaded_at(client: TestClient) -> None:
    client.post("/api/documents", files={"file": ("a.txt", b"hello", "text/plain")})

    response = client.get("/api/documents")

    assert response.status_code == 200
    parsed = datetime.fromisoformat(response.json()[0]["uploaded_at"])
    assert parsed.utcoffset() == timedelta(0)
