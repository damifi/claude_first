---
id: T-018
title: Normalize DocumentOut timestamps to UTC in a validator
feature: F-005
status: done
area: backend
depends_on: []
---

## Goal
Move the naive→UTC timestamp fix from `list_documents` into `DocumentOut`, so every endpoint
returns timezone-aware timestamps before F-005 adds new fields (retro F-004 constraint).

## Acceptance criteria
- [x] `DocumentOut` built from a naive `uploaded_at` serializes it as ISO 8601 with UTC offset
      (`+00:00` or `Z`), with the same wall-clock value; an aware value is returned unchanged.
- [x] `POST /api/documents` (unit test, SQLite in memory) returns `uploaded_at` with a timezone.
- [x] `GET /api/documents` (unit test, SQLite in memory) still returns `uploaded_at` with a
      timezone.
- [x] `list_documents` no longer contains its own naive→UTC conversion.
- [x] Existing document tests (unit + integration) stay green unchanged.
- [x] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- `backend/src/backend/documents.py`: a Pydantic `field_validator` (mode `after`) on
  `uploaded_at` is enough; write it so it can later be applied to `indexed_at` too (T-022).
- Pure refactor: no contract change on Postgres.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
- 2026-11-30 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
- 2026-11-30 orchestrator: AI review: 0 findings
