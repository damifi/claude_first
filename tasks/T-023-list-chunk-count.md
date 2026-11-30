---
id: T-023
title: Return chunk count and index state in the document list
feature: F-005
status: ready
area: backend
risk: normal
depends_on: [T-022]
---

## Goal
`GET /api/documents` tells the client for each document whether it is indexed and how many chunks
it has.

## Acceptance criteria
- [ ] Each item of `GET /api/documents` has `chunk_count` = number of rows in `chunks` for that
      document and `indexed_at` (ISO 8601 with timezone, or `null`).
- [ ] A document with `indexed_at` `NULL` and no chunks is listed with `chunk_count: 0` and
      `indexed_at: null` (not omitted from the list).
- [ ] With several documents having different chunk counts (including 0), every item carries its
      own count; order is unchanged (newest `uploaded_at` first, ties: higher `id` first).
- [ ] The list query loads neither `documents.content` nor `chunks.content` / `chunks.embedding`
      (e.g. test the selected columns, or assert via SQL echo / statement inspection).
- [ ] Integration test against the Compose DB: upload (fake embedder) → the list shows the
      document with the same `chunk_count` and `indexed_at` as the `201` response; the test
      leaves no rows behind.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- `backend/src/backend/documents.py`, `list_documents`: outer join + `group by` or a correlated
  `count` subquery, one query for the whole list (no query per document).
- Out of scope: pagination, chunk details in the API.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
