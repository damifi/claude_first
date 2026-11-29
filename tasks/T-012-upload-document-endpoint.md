---
id: T-012
title: Add POST /api/documents to upload and validate .txt/.md files
feature: F-004
status: done
area: backend
depends_on: [T-011]
---

## Goal
Let the client upload one `.txt` or `.md` file that the backend validates and stores with its
metadata in the `documents` table, following the contract in F-004.

## Acceptance criteria
- [x] `POST /api/documents` with a valid UTF-8 `.txt` or `.md` file in the multipart field
      `file` returns `201` with `{"id", "filename", "content_type", "size_bytes", "uploaded_at"}`;
      `content_type` is `text/plain` for `.txt` and `text/markdown` for `.md`; the extension
      check is case-insensitive (`NOTES.MD` is accepted).
- [x] The stored row contains the decoded text (leading UTF-8 BOM removed), the byte size of the
      upload, and the SHA-256 hex digest of the uploaded bytes; the response contains neither
      content nor hash.
- [x] Only the basename of the submitted file name is stored (e.g. `dir/notes.md` → `notes.md`).
- [x] Other extensions (e.g. `.pdf`, no extension) → `415`
      `{"detail": "Only .txt and .md files are supported"}`.
- [x] A file of 1 048 577 bytes → `413` `{"detail": "File is larger than 1 MB"}`; a file of
      exactly 1 048 576 bytes is accepted.
- [x] An empty file → `422` `{"detail": "File is empty"}`.
- [x] Invalid UTF-8 (e.g. bytes `b"\xff\xfe"`) or content containing a NUL byte → `422`
      `{"detail": "File is not valid UTF-8 text"}`.
- [x] A file name longer than 255 characters → `422` `{"detail": "File name is too long"}`.
- [x] Uploading bytes identical to an existing document (any file name) → `409`
      `{"detail": "This file has already been uploaded as '<existing filename>'"}` and no new
      row; a unique-constraint violation from a concurrent duplicate also yields `409`.
- [x] A request without the `file` field → `422`.
- [x] Unit tests cover all cases above using SQLite in memory via `app.dependency_overrides`
      for `get_session`; no real database.
- [x] Integration test (marked `integration`): an upload against the Compose DB returns `201`
      and the row exists; the test deletes the row it created.
- [x] A file name containing a control character (Unicode category Cc, e.g. NUL) → `422`
      `{"detail": "File name contains invalid characters"}` and no row (added after the AI review
      on PR #18; approved by the human).
- [x] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Suggested: `backend/src/backend/documents.py` with an `APIRouter(prefix="/api/documents")`,
  included in `main.py`; Pydantic `DocumentOut` response model. Put validation in a pure
  function (filename + bytes → result or error) and test it directly as well.
- Read at most `1_048_576 + 1` bytes from the `UploadFile` (`await file.read(MAX + 1)`) to detect
  oversize uploads without reading unbounded data.
- Decode with `bytes.decode("utf-8-sig")` (strict) and reject `"\x00" in text`.
- Look up the hash before inserting (for the existing filename in the 409 message); catch
  `IntegrityError` on commit as the fallback.
- SQLite in tests: `create_engine("sqlite://", poolclass=StaticPool,
  connect_args={"check_same_thread": False})` + `Base.metadata.create_all`. Don't let the
  lifespan run migrations against the real DB in unit tests.
- Out of scope: list/delete endpoints (T-013), any frontend work, 503 handling when the DB is down.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 1 fix round(s)
- 2026-11-29 orchestrator: CI failed (integration test assumed existing schema); fixed, reviewer APPROVE in round 3 (2 fix rounds total)
- 2026-11-29 orchestrator: AI review finding (control characters in file name → 500 on Postgres) fixed with human approval; reviewer APPROVE in round 4
