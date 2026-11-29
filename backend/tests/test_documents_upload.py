import hashlib
from collections.abc import Iterator
from datetime import datetime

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

MAX_BYTES = 1_048_576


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


def upload(
    client: TestClient, name: str, data: bytes, content_type: str = "application/octet-stream"
) -> httpx.Response:
    return client.post("/api/documents", files={"file": (name, data, content_type)})


def upload_raw_filename(client: TestClient, name: str, data: bytes) -> httpx.Response:
    """Send a multipart body with the file name verbatim.

    httpx's `files=` percent-encodes control characters, so a NUL never reaches the
    handler that way; a hand-built body (as a non-browser client could send) does.
    """
    boundary = "T012BOUNDARY"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
        "Content-Type: text/plain\r\n\r\n"
    )
    body = head.encode() + data + f"\r\n--{boundary}--\r\n".encode()
    return client.post(
        "/api/documents",
        content=body,
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
    )


def rows(session: Session) -> list[Document]:
    session.expire_all()
    return list(session.scalars(select(Document)))


def test_upload_txt_returns_201_with_metadata(client: TestClient) -> None:
    response = upload(client, "notes.txt", b"hello")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "filename", "content_type", "size_bytes", "uploaded_at"}
    assert isinstance(body["id"], int)
    assert body["filename"] == "notes.txt"
    assert body["content_type"] == "text/plain"
    assert body["size_bytes"] == 5
    assert body["uploaded_at"]


def test_upload_md_gets_markdown_content_type(client: TestClient) -> None:
    response = upload(client, "notes.md", b"# Title", "text/plain")

    assert response.status_code == 201
    assert response.json()["content_type"] == "text/markdown"


def test_extension_check_is_case_insensitive(client: TestClient) -> None:
    response = upload(client, "NOTES.MD", b"# Title")

    assert response.status_code == 201
    assert response.json()["content_type"] == "text/markdown"
    assert response.json()["filename"] == "NOTES.MD"


def test_stored_row_has_text_size_and_sha256(client: TestClient, session: Session) -> None:
    data = "héllo wörld ✓".encode()

    response = upload(client, "u.txt", data)

    assert response.status_code == 201
    [row] = rows(session)
    assert row.content == "héllo wörld ✓"
    assert row.size_bytes == len(data)
    assert row.content_sha256 == hashlib.sha256(data).hexdigest()
    assert row.filename == "u.txt"
    assert row.content_type == "text/plain"


def test_response_contains_neither_content_nor_hash(client: TestClient) -> None:
    body = upload(client, "a.txt", b"secret text").json()

    assert "content" not in body
    assert "content_sha256" not in body
    assert "secret text" not in str(body)


def test_leading_bom_is_removed_from_content_but_hash_covers_raw_bytes(
    client: TestClient, session: Session
) -> None:
    data = b"\xef\xbb\xbfhello"

    response = upload(client, "bom.txt", data)

    assert response.status_code == 201
    [row] = rows(session)
    assert row.content == "hello"
    assert row.size_bytes == len(data)
    assert row.content_sha256 == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize(
    ("submitted", "stored"),
    [
        ("dir/notes.md", "notes.md"),
        ("C:\\Users\\me\\notes.txt", "notes.txt"),
        ("../../etc/notes.txt", "notes.txt"),
    ],
)
def test_only_basename_of_filename_is_stored(
    client: TestClient, session: Session, submitted: str, stored: str
) -> None:
    response = upload(client, submitted, b"x")

    assert response.status_code == 201
    assert response.json()["filename"] == stored
    assert [r.filename for r in rows(session)] == [stored]


def test_unicode_filename_is_kept(client: TestClient) -> None:
    response = upload(client, "заметки ✓.md", b"x")

    assert response.status_code == 201
    assert response.json()["filename"] == "заметки ✓.md"


@pytest.mark.parametrize("name", ["doc.pdf", "README", "archive.txt.zip", "notes.txt.exe"])
def test_unsupported_extension_returns_415(client: TestClient, session: Session, name: str) -> None:
    response = upload(client, name, b"hello")

    assert response.status_code == 415
    assert response.json() == {"detail": "Only .txt and .md files are supported"}
    assert rows(session) == []


def test_file_of_exactly_one_mb_is_accepted(client: TestClient) -> None:
    response = upload(client, "big.txt", b"a" * MAX_BYTES)

    assert response.status_code == 201
    assert response.json()["size_bytes"] == MAX_BYTES


def test_file_one_byte_over_one_mb_returns_413(client: TestClient, session: Session) -> None:
    response = upload(client, "big.txt", b"a" * (MAX_BYTES + 1))

    assert response.status_code == 413
    assert response.json() == {"detail": "File is larger than 1 MB"}
    assert rows(session) == []


def test_empty_file_returns_422(client: TestClient, session: Session) -> None:
    response = upload(client, "empty.txt", b"")

    assert response.status_code == 422
    assert response.json() == {"detail": "File is empty"}
    assert rows(session) == []


@pytest.mark.parametrize("data", [b"\xff\xfe", b"abc\x00def", b"\x00"])
def test_invalid_utf8_or_nul_byte_returns_422(
    client: TestClient, session: Session, data: bytes
) -> None:
    response = upload(client, "bad.txt", data)

    assert response.status_code == 422
    assert response.json() == {"detail": "File is not valid UTF-8 text"}
    assert rows(session) == []


def test_filename_of_255_characters_is_accepted(client: TestClient) -> None:
    name = "a" * 251 + ".txt"
    assert len(name) == 255

    assert upload(client, name, b"x").status_code == 201


def test_filename_longer_than_255_characters_returns_422(
    client: TestClient, session: Session
) -> None:
    name = "a" * 252 + ".txt"
    assert len(name) == 256

    response = upload(client, name, b"x")

    assert response.status_code == 422
    assert response.json() == {"detail": "File name is too long"}
    assert rows(session) == []


@pytest.mark.parametrize("name", ["a\x00.txt", "a\x1f.md", "\x01notes.txt", "tab\there.txt"])
def test_control_character_in_filename_returns_422(
    client: TestClient, session: Session, name: str
) -> None:
    response = upload_raw_filename(client, name, b"hello")

    assert response.status_code == 422
    assert response.json() == {"detail": "File name contains invalid characters"}
    assert rows(session) == []


def test_unsupported_extension_wins_over_invalid_filename_characters(
    client: TestClient, session: Session
) -> None:
    response = upload_raw_filename(client, "a\x00.pdf", b"hello")

    assert response.status_code == 415
    assert rows(session) == []


def test_duplicate_content_returns_409_naming_existing_file(
    client: TestClient, session: Session
) -> None:
    assert upload(client, "first.txt", b"same bytes").status_code == 201

    response = upload(client, "second.md", b"same bytes")

    assert response.status_code == 409
    assert response.json() == {"detail": "This file has already been uploaded as 'first.txt'"}
    assert len(rows(session)) == 1


def test_different_content_with_same_name_is_accepted(client: TestClient, session: Session) -> None:
    assert upload(client, "a.txt", b"one").status_code == 201
    assert upload(client, "a.txt", b"two").status_code == 201
    assert len(rows(session)) == 2


def test_missing_file_field_returns_422(client: TestClient) -> None:
    response = client.post("/api/documents")

    assert response.status_code == 422


def test_wrong_field_name_returns_422(client: TestClient) -> None:
    response = client.post("/api/documents", files={"upload": ("a.txt", b"x", "text/plain")})

    assert response.status_code == 422


@pytest.mark.integration
def test_upload_against_real_database_stores_row_and_cleans_up() -> None:
    app.dependency_overrides.clear()
    data = b"integration upload test T-012 " + b"unique-7f3a9c"
    digest = hashlib.sha256(data).hexdigest()
    engine = get_engine()
    run_migrations(engine)  # fresh DB (e.g. CI) has no schema yet; idempotent
    try:
        with Session(engine) as db:  # remove leftovers of a previously aborted run
            for old in db.scalars(select(Document).where(Document.content_sha256 == digest)):
                db.delete(old)
            db.commit()

        response = upload(TestClient(app), "integration.txt", data)

        assert response.status_code == 201
        assert datetime.fromisoformat(response.json()["uploaded_at"]).tzinfo is not None
        doc_id = response.json()["id"]
        with Session(engine) as db:
            row = db.get(Document, doc_id)
            assert row is not None
            assert row.content_sha256 == digest
            assert row.content == data.decode()
    finally:
        with Session(engine) as db:
            for created in db.scalars(select(Document).where(Document.content_sha256 == digest)):
                db.delete(created)
            db.commit()


@pytest.mark.integration
def test_nul_in_filename_returns_422_not_500_against_real_database() -> None:
    app.dependency_overrides.clear()
    data = b"integration nul filename test T-012 " + b"unique-c41e8d"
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
        # raise_server_exceptions=False: today Postgres rejects the NUL and the request 500s
        client = TestClient(app, raise_server_exceptions=False)
        response = upload_raw_filename(client, "a\x00.txt", data)

        assert response.status_code == 422
        assert response.json() == {"detail": "File name contains invalid characters"}
        with Session(engine) as db:
            assert list(db.scalars(select(Document).where(Document.content_sha256 == digest))) == []
    finally:
        cleanup()
