---
id: T-013
title: Add GET /api/documents and DELETE /api/documents/{id}
feature: F-004
status: done
area: backend
depends_on: [T-012]
---

## Goal
Let the client list all stored documents (metadata only) and delete a single document, following
the contract in F-004.

## Acceptance criteria
- [x] `GET /api/documents` returns `200` with `[]` when no documents exist.
- [x] `GET /api/documents` returns every document as `{"id", "filename", "content_type",
      "size_bytes", "uploaded_at"}` (no content, no hash), newest `uploaded_at` first; for equal
      `uploaded_at` the higher `id` comes first.
- [x] `uploaded_at` is serialized as an ISO 8601 string with a timezone.
- [x] `DELETE /api/documents/{id}` for an existing document returns `204` with an empty body;
      afterwards the document is no longer in `GET /api/documents`, other documents remain.
- [x] `DELETE /api/documents/{id}` for an unknown id returns `404`
      `{"detail": "Document not found"}`; a non-integer id returns `422`.
- [x] After deleting a document, the same bytes can be uploaded again (`201`, not `409`).
- [x] Unit tests cover all cases above using SQLite in memory via `app.dependency_overrides`;
      no real database.
- [x] Integration test (marked `integration`): upload → listed → delete → not listed against the
      Compose DB; the test leaves no rows behind.
- [x] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Same router as T-012 (`backend/src/backend/documents.py`), reuse `DocumentOut`.
- Select only the metadata columns for the list (don't load `content`).
- Timezone: SQLite drops tzinfo; make sure the response still carries a timezone (e.g. treat
  naive values as UTC) and assert exact timestamps only in the integration test.
- Out of scope: pagination, filtering, bulk delete, fetching a single document or its content.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
