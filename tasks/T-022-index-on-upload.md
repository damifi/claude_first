---
id: T-022
title: Chunk and embed a document during upload
feature: F-005
status: ready
area: backend
risk: normal
depends_on: [T-018, T-019, T-020, T-021]
---

## Goal
`POST /api/documents` stores the document together with its chunks and vectors in one
transaction and reports `chunk_count` and `indexed_at`, per the F-005 contract.

## Acceptance criteria
- [ ] `DocumentOut` has `chunk_count: int` and `indexed_at: datetime | None`; `indexed_at` gets
      the same naive→UTC normalization as `uploaded_at` (T-018).
- [ ] A valid upload returns `201` with `chunk_count` equal to the number of chunks
      `split_into_chunks` produces for the text and `indexed_at` set (ISO 8601 with timezone).
- [ ] Afterwards the `chunks` table holds exactly those chunks for the document: `chunk_index`
      0..n-1 in order, `content` equal to the chunk texts, each `embedding` equal to the
      embedder's vector for that text (unit test with the fake embedder).
- [ ] A whitespace-only file returns `201` with `chunk_count: 0` and `indexed_at` set.
- [ ] The embedder is called only for accepted uploads: not for rejected files (415/413/422) and
      not for duplicates (409).
- [ ] If the embedder raises, the response is `500 {"detail": "Could not index the document"}`,
      neither a document nor chunks are stored, and uploading the same file again afterwards
      (with a working embedder) returns `201`, not `409`.
- [ ] Integration test against the Compose DB (fake embedder via `dependency_overrides`): upload →
      chunk rows with 384-dim vectors exist → `DELETE /api/documents/{id}` → no chunk rows remain
      for that id; the test leaves no rows behind.
- [ ] Routes get the embedder through the `get_embedder` dependency; no test in this task loads
      the real model.
- [ ] The approved F-005 decisions (chunk size/overlap, model, backfill, synchronous indexing,
      failure handling) are recorded in the "Technical decisions" table of `docs/PRODUCT.md`.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Put the indexing in a reusable function (e.g. `index_document(session, document, embedder)
  -> int` in `backend/src/backend/indexing.py`) that chunks, embeds, replaces the document's
  chunks and sets `indexed_at`, without committing; T-024 reuses it for the backfill.
- Order in `upload_document`: validate → duplicate check → add document → flush → index → commit.
  Catch embedder errors, roll back, raise the 500. Don't swallow other exceptions silently.
- `GET /api/documents` is changed in T-023; until then it may return `chunk_count: 0` /
  `indexed_at` from the row, but it must keep working.
- Out of scope: list query, backfill, frontend.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
