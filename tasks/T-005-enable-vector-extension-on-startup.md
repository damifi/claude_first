---
id: T-005
title: Enable the pgvector extension on backend startup
feature: F-001
status: done
area: backend
depends_on: [T-003]
branch: null
pr: null
---

## Goal
Ensure the `vector` extension exists in the database whenever the backend starts, without making
the backend unusable when the DB is down.

## Acceptance criteria
- [x] `ensure_vector_extension(engine)` executes `CREATE EXTENSION IF NOT EXISTS vector` and is
      idempotent (calling it twice succeeds).
- [x] The FastAPI lifespan calls `ensure_vector_extension` on startup.
- [x] When the DB is unreachable at startup, the app still starts: a `TestClient(app)` context
      can call `GET /api/health` and gets `200`, and a warning is logged (unit test, e.g. with an
      engine pointing at an unreachable port or a fake that raises; assert via `caplog`).
- [x] Integration test (marked `integration`): after calling `ensure_vector_extension` against
      the Compose DB, `SELECT extname FROM pg_extension WHERE extname = 'vector'` returns one row.
- [x] Integration test: starting the app with `TestClient(app)` against the Compose DB results
      in the `vector` extension being present.
- [x] `uv run pytest` and `uv run ruff check .` pass.

## Notes
- Put `ensure_vector_extension` in `backend/src/backend/db.py`; wire it via a `lifespan`
  context manager in `main.py`. Run it inside a transaction (`engine.begin()`).
- Catch only connection/operational errors for the "DB down" path; let programming errors surface.
- Do not install the `pgvector` Python package and do not create any tables (later feature).
- Likely moves into the first Alembic migration once migrations exist (F-001 open question 3).

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
- 2026-11-27 orchestrator: implemented; reviewer APPROVE after 1 fix round(s)
