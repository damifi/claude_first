---
id: T-004
title: Add GET /api/health/db reporting database connectivity
feature: F-001
status: ready
area: backend
depends_on: [T-003]
branch: null
pr: null
---

## Goal
Expose database connectivity via an HTTP endpoint so developers (and later the frontend) can see
whether the backend can reach Postgres.

## Acceptance criteria
- [ ] `GET /api/health/db` returns `200` with body `{"database": "ok"}` when the DB check succeeds
      (unit test with the check overridden via FastAPI dependency override; no live DB).
- [ ] `GET /api/health/db` returns `503` with body `{"database": "unavailable"}` when the DB check
      fails (unit test, no live DB); the body contains no exception text.
- [ ] Response body is defined by a Pydantic model.
- [ ] `GET /api/health` still returns `200 {"status": "ok"}` and does not touch the DB (existing
      test unchanged and passing).
- [ ] Integration test (marked `integration`): with the Compose DB running, `GET /api/health/db`
      returns `200 {"database": "ok"}`.
- [ ] `uv run pytest` and `uv run ruff check .` pass.

## Notes
- Endpoint in `backend/src/backend/main.py` (or a small router module); use `check_database`
  from `backend/src/backend/db.py` behind a dependency so tests can override it.
- Out of scope: frontend display of DB status, readiness checks beyond `SELECT 1`.

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
