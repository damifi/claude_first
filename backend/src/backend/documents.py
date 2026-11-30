import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db import get_session
from backend.models import Document

MAX_BYTES = 1_048_576
MAX_FILENAME_LENGTH = 255
CONTENT_TYPES = {".txt": "text/plain", ".md": "text/markdown"}

router = APIRouter(prefix="/api/documents", tags=["documents"])


class UploadError(Exception):
    """A rejected upload, carrying the HTTP status and message for the client."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    content: str


def validate_upload(filename: str, data: bytes) -> ValidatedUpload:
    """Validate an uploaded file; raise UploadError if it is not acceptable."""
    name = re.split(r"[\\/]", filename)[-1]
    extension = name[name.rfind(".") :].lower() if "." in name else ""
    content_type = CONTENT_TYPES.get(extension)
    if content_type is None:
        raise UploadError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only .txt and .md files are supported"
        )
    if len(name) > MAX_FILENAME_LENGTH:
        raise UploadError(status.HTTP_422_UNPROCESSABLE_CONTENT, "File name is too long")
    if any(unicodedata.category(char) == "Cc" for char in name):
        raise UploadError(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "File name contains invalid characters"
        )
    if len(data) > MAX_BYTES:
        raise UploadError(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 1 MB")
    if not data:
        raise UploadError(status.HTTP_422_UNPROCESSABLE_CONTENT, "File is empty")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\x00"
    if "\x00" in text:
        raise UploadError(status.HTTP_422_UNPROCESSABLE_CONTENT, "File is not valid UTF-8 text")
    return ValidatedUpload(
        filename=name,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        content=text,
    )


def _ensure_utc(value: datetime) -> datetime:
    """Attach UTC to a naive datetime (same wall-clock); leave aware ones unchanged.

    Some drivers (SQLite) return naive values; stored times are UTC.
    """
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime

    _utc_uploaded_at = field_validator("uploaded_at", mode="after")(_ensure_utc)


def _duplicate(existing_name: str) -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT,
        f"This file has already been uploaded as '{existing_name}'",
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile,
    session: Annotated[Session, Depends(get_session)],
) -> Document:
    """Validate and store one .txt or .md file."""
    data = file.file.read(MAX_BYTES + 1)
    try:
        upload = validate_upload(file.filename or "", data)
    except UploadError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc

    existing = session.scalar(select(Document).where(Document.content_sha256 == upload.sha256))
    if existing is not None:
        raise _duplicate(existing.filename)

    document = Document(
        filename=upload.filename,
        content_type=upload.content_type,
        size_bytes=upload.size_bytes,
        content_sha256=upload.sha256,
        content=upload.content,
    )
    session.add(document)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        winner = session.scalar(select(Document).where(Document.content_sha256 == upload.sha256))
        raise _duplicate(winner.filename if winner else upload.filename) from exc
    session.refresh(document)
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(session: Annotated[Session, Depends(get_session)]) -> list[DocumentOut]:
    """List document metadata (never the content), newest upload first."""
    rows = session.execute(
        select(
            Document.id,
            Document.filename,
            Document.content_type,
            Document.size_bytes,
            Document.uploaded_at,
        ).order_by(Document.uploaded_at.desc(), Document.id.desc())
    )
    return [
        DocumentOut(
            id=row.id,
            filename=row.filename,
            content_type=row.content_type,
            size_bytes=row.size_bytes,
            uploaded_at=row.uploaded_at,
        )
        for row in rows
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Delete one document by id."""
    result = session.execute(delete(Document).where(Document.id == document_id))
    session.commit()
    if result.rowcount == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
