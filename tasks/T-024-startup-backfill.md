---
id: T-024
title: Index not-yet-indexed documents at backend startup
feature: F-005
status: ready
area: backend
risk: normal
depends_on: [T-022]
---

## Goal
Documents uploaded before F-005 (and any document whose indexing never happened) get indexed
automatically once, when the backend starts.

## Acceptance criteria
- [ ] `index_pending_documents(engine, embedder) -> int` indexes every document with
      `indexed_at IS NULL` (chunks stored, `indexed_at` set) and returns how many it indexed;
      documents that already have `indexed_at` are not touched and the embedder is not called for
      them.
- [ ] Running it twice in a row: the second run returns `0` and changes nothing (no duplicate
      chunks).
- [ ] With no pending documents the embedder's model is not loaded (fake/recording embedder:
      `embed_passages` not called).
- [ ] If indexing one document fails, the documents indexed before it stay indexed (one
      transaction per document) and the failed one stays `indexed_at IS NULL`.
- [ ] The lifespan calls it after `run_migrations` with the engine and `get_embedder()`, and logs
      the number of indexed documents.
- [ ] If it raises (anything other than the existing DB-unreachable path, e.g. the model download
      fails), the app still starts and serves `/api/health` with `200`; a warning is logged.
- [ ] If the DB is unreachable at startup, the backfill is not attempted (existing warning path).
- [ ] No unit test runs the backfill against the real DB or loads the real model: existing tests
      that enter the lifespan stub it (like `run_migrations` via the `no_migrations` fixture).
- [ ] Integration test against the Compose DB (fake embedder): a document inserted with
      `indexed_at` `NULL` and no chunks is indexed by `index_pending_documents`; the test leaves
      no rows behind.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Reuse `index_document` from T-022. Suggested home: `backend/src/backend/indexing.py`.
- `backend/src/backend/main.py` lifespan; `backend/tests/conftest.py` (`no_migrations`) and tests
  using `TestClient(app)` as a context manager (`test_vector_extension.py`,
  `test_migrations_startup.py`).
- Two processes backfilling the same document at once can hit the unique
  (`document_id`, `chunk_index`) constraint; that failure is just logged (covered by the
  per-document failure criterion).
- Out of scope: a re-index endpoint or button, background threads, re-indexing indexed documents.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
