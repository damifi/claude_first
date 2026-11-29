import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.db import get_engine, get_session
from backend.main import app
from backend.migrations import run_migrations
from backend.models import Base, Document

METADATA_KEYS = {"id", "filename", "content_type", "size_bytes", "uploaded_at"}


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override
    # No context manager: the lifespan (migrations against the real DB) must not run.
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client: TestClient, name: str, data: bytes) -> httpx.Response:
    return client.post("/api/documents", files={"file": (name, data, "text/plain")})


def add_document(session: Session, name: str, uploaded_at: datetime) -> Document:
    data = name.encode()
    doc = Document(
        filename=name,
        content_type="text/plain",
        size_bytes=len(data),
        content_sha256=hashlib.sha256(data).hexdigest(),
        content="secret body of " + name,
        uploaded_at=uploaded_at,
    )
    session.add(doc)
    session.commit()
    return doc


def test_list_returns_empty_array_when_no_documents(client: TestClient) -> None:
    response = client.get("/api/documents")

    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_metadata_only(client: TestClient) -> None:
    created = upload(client, "notes.md", b"# secret heading").json()

    response = client.get("/api/documents")

    assert response.status_code == 200
    [item] = response.json()
    assert set(item) == METADATA_KEYS
    assert item["id"] == created["id"]
    assert item["filename"] == "notes.md"
    assert item["content_type"] == "text/markdown"
    assert item["size_bytes"] == len(b"# secret heading")
    assert "secret heading" not in str(item)


def test_list_is_sorted_newest_uploaded_at_first(client: TestClient, session: Session) -> None:
    middle = add_document(session, "middle.txt", datetime(2026, 5, 1, 12, 0, tzinfo=UTC))
    oldest = add_document(session, "oldest.txt", datetime(2026, 1, 1, 12, 0, tzinfo=UTC))
    newest = add_document(session, "newest.txt", datetime(2026, 9, 1, 12, 0, tzinfo=UTC))

    ids = [item["id"] for item in client.get("/api/documents").json()]

    assert ids == [newest.id, middle.id, oldest.id]


def test_list_breaks_equal_uploaded_at_ties_by_higher_id_first(
    client: TestClient, session: Session
) -> None:
    same = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    first = add_document(session, "a.txt", same)
    second = add_document(session, "b.txt", same)
    third = add_document(session, "c.txt", same)
    older = add_document(session, "d.txt", datetime(2026, 1, 1, tzinfo=UTC))

    ids = [item["id"] for item in client.get("/api/documents").json()]

    assert ids == [third.id, second.id, first.id, older.id]


def test_list_uploaded_at_is_iso_8601_with_timezone(client: TestClient) -> None:
    upload(client, "a.txt", b"one")

    [item] = client.get("/api/documents").json()

    assert datetime.fromisoformat(item["uploaded_at"]).tzinfo is not None


def test_list_uploaded_at_has_timezone_for_naive_stored_value(
    client: TestClient, session: Session
) -> None:
    # SQLite drops tzinfo on read; the API must still report a timezone.
    add_document(session, "naive.txt", datetime(2026, 5, 1, 12, 0))

    [item] = client.get("/api/documents").json()

    assert datetime.fromisoformat(item["uploaded_at"]).tzinfo is not None


def test_delete_existing_returns_204_with_empty_body(client: TestClient) -> None:
    doc_id = upload(client, "a.txt", b"one").json()["id"]

    response = client.delete(f"/api/documents/{doc_id}")

    assert response.status_code == 204
    assert response.content == b""


def test_deleted_document_is_gone_from_list_and_others_remain(client: TestClient) -> None:
    keep_a = upload(client, "a.txt", b"one").json()["id"]
    gone = upload(client, "b.txt", b"two").json()["id"]
    keep_c = upload(client, "c.txt", b"three").json()["id"]

    assert client.delete(f"/api/documents/{gone}").status_code == 204

    ids = [item["id"] for item in client.get("/api/documents").json()]
    assert sorted(ids) == sorted([keep_a, keep_c])


def test_delete_removes_row_from_database(client: TestClient, session: Session) -> None:
    doc_id = upload(client, "a.txt", b"one").json()["id"]

    client.delete(f"/api/documents/{doc_id}")

    session.expire_all()
    assert session.get(Document, doc_id) is None


def test_delete_unknown_id_returns_404(client: TestClient) -> None:
    response = client.delete("/api/documents/9999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found"}


def test_delete_same_document_twice_returns_404_the_second_time(client: TestClient) -> None:
    doc_id = upload(client, "a.txt", b"one").json()["id"]

    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    second = client.delete(f"/api/documents/{doc_id}")

    assert second.status_code == 404
    assert second.json() == {"detail": "Document not found"}


@pytest.mark.parametrize("bad_id", ["abc", "1.5", "1abc"])
def test_delete_non_integer_id_returns_422(client: TestClient, bad_id: str) -> None:
    assert client.delete(f"/api/documents/{bad_id}").status_code == 422


def test_delete_does_not_remove_other_documents_when_id_unknown(
    client: TestClient, session: Session
) -> None:
    upload(client, "a.txt", b"one")

    assert client.delete("/api/documents/9999").status_code == 404

    listed = client.get("/api/documents")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_same_bytes_can_be_uploaded_again_after_delete(client: TestClient) -> None:
    doc_id = upload(client, "a.txt", b"same bytes").json()["id"]
    assert upload(client, "dup.txt", b"same bytes").status_code == 409

    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    again = upload(client, "a.txt", b"same bytes")

    assert again.status_code == 201
    assert len(client.get("/api/documents").json()) == 1


@pytest.mark.integration
def test_upload_list_delete_roundtrip_against_real_database() -> None:
    app.dependency_overrides.clear()
    data = b"integration list/delete test T-013 " + b"unique-5b2d71"
    digest = hashlib.sha256(data).hexdigest()
    engine = get_engine()
    run_migrations(engine)  # fresh DB (e.g. CI) has no schema yet; idempotent

    def cleanup() -> None:
        with Session(engine) as db:
            for old in db.scalars(select(Document).where(Document.content_sha256 == digest)):
                db.delete(old)
            db.commit()

    cleanup()
    try:
        client = TestClient(app)
        created = upload(client, "roundtrip.txt", data)
        assert created.status_code == 201
        doc_id = created.json()["id"]

        listed = {item["id"]: item for item in client.get("/api/documents").json()}
        assert doc_id in listed
        assert set(listed[doc_id]) == METADATA_KEYS
        assert listed[doc_id]["uploaded_at"] == created.json()["uploaded_at"]
        assert datetime.fromisoformat(listed[doc_id]["uploaded_at"]).tzinfo is not None

        assert client.delete(f"/api/documents/{doc_id}").status_code == 204

        assert doc_id not in [item["id"] for item in client.get("/api/documents").json()]
        assert client.delete(f"/api/documents/{doc_id}").status_code == 404
        with Session(engine) as db:
            assert db.get(Document, doc_id) is None
    finally:
        cleanup()
