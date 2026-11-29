import hashlib
from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.db import get_session
from backend.documents import MAX_BYTES, UploadError, validate_upload
from backend.main import app
from backend.models import Base


def test_validate_upload_returns_normalized_result() -> None:
    data = b"\xef\xbb\xbfhi"

    result = validate_upload("a/b/Notes.MD", data)

    assert result.filename == "Notes.MD"
    assert result.content_type == "text/markdown"
    assert result.content == "hi"
    assert result.size_bytes == len(data)
    assert result.sha256 == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize(
    ("filename", "data", "status_code", "detail"),
    [
        ("a.pdf", b"x", 415, "Only .txt and .md files are supported"),
        ("a", b"x", 415, "Only .txt and .md files are supported"),
        ("a.txt", b"a" * (MAX_BYTES + 1), 413, "File is larger than 1 MB"),
        ("a.txt", b"", 422, "File is empty"),
        ("a.txt", b"\xff\xfe", 422, "File is not valid UTF-8 text"),
        ("a.txt", b"a\x00b", 422, "File is not valid UTF-8 text"),
        ("a" * 252 + ".txt", b"x", 422, "File name is too long"),
    ],
)
def test_validate_upload_rejects(filename: str, data: bytes, status_code: int, detail: str) -> None:
    with pytest.raises(UploadError) as exc_info:
        validate_upload(filename, data)

    assert exc_info.value.status_code == status_code
    assert exc_info.value.detail == detail


INVALID_NAME = "File name contains invalid characters"


@pytest.mark.parametrize("char", ["\x00", "\x01", "\x1f", "\x7f", "\n", "\t", "\x85"])
def test_validate_upload_rejects_control_character_in_filename(char: str) -> None:
    with pytest.raises(UploadError) as exc_info:
        validate_upload(f"a{char}b.txt", b"x")

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail == INVALID_NAME


def test_validate_upload_checks_characters_of_basename_only() -> None:
    with pytest.raises(UploadError) as exc_info:
        validate_upload("dir/a\x00.txt", b"x")
    assert exc_info.value.detail == INVALID_NAME

    # path stripping happens first, so a control character in a stripped directory part is fine
    assert validate_upload("dir\x00/ok.txt", b"x").filename == "ok.txt"


def test_validate_upload_accepts_normal_unicode_filename() -> None:
    assert validate_upload("заметки ✓ 日本語.md", b"x").filename == "заметки ✓ 日本語.md"


@pytest.mark.parametrize(
    ("filename", "data", "status_code", "detail"),
    [
        ("a\x00.pdf", b"x", 415, "Only .txt and .md files are supported"),
        ("a\x00" + "a" * 260 + ".txt", b"x", 422, "File name is too long"),
        ("a\x00.txt", b"a" * (MAX_BYTES + 1), 422, INVALID_NAME),
        ("a\x00.txt", b"", 422, INVALID_NAME),
        ("a\x00.txt", b"\xff\xfe", 422, INVALID_NAME),
    ],
)
def test_validate_upload_filename_characters_check_order(
    filename: str, data: bytes, status_code: int, detail: str
) -> None:
    with pytest.raises(UploadError) as exc_info:
        validate_upload(filename, data)

    assert exc_info.value.status_code == status_code
    assert exc_info.value.detail == detail


def test_integrity_error_on_commit_returns_409() -> None:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)

    def override() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = override
    try:
        with patch.object(
            Session, "commit", side_effect=IntegrityError("stmt", {}, Exception("dup"))
        ):
            response = TestClient(app).post(
                "/api/documents", files={"file": ("race.txt", b"race", "text/plain")}
            )
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    assert response.status_code == 409
    assert "already been uploaded" in response.json()["detail"]
