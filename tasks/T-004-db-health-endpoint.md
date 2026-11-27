---
id: T-004
title: Add GET /api/health/db reporting database connectivity
feature: F-001
status: done
area: backend
depends_on: [T-003]
branch: null
pr: null
---

## Goal
Expose database connectivity via an HTTP endpoint so developers (and later the frontend) can see
whether the backend can reach Postgres.

## Acceptance criteria
- [x] `GET /api/health/db` returns `200` with body `{"database": "ok"}` when the DB check succeeds
      (unit test with the check overridden via FastAPI dependency override; no live DB).
- [x] `GET /api/health/db` returns `503` with body `{"database": "unavailable"}` when the DB check
      fails (unit test, no live DB); the body contains no exception text.
- [x] Response body is defined by a Pydantic model.
- [x] `GET /api/health` still returns `200 {"status": "ok"}` and does not touch the DB (existing
      test unchanged and passing).
- [x] Integration test (marked `integration`): with the Compose DB running, `GET /api/health/db`
      returns `200 {"database": "ok"}`.
- [x] The default `DATABASE_URL` uses `127.0.0.1` instead of `localhost`
      (`postgresql+psycopg://app:app@127.0.0.1:5432/app`) in `Settings` and
      `backend/.env.example`; the T-002 config tests expect the new default.
- [x] `uv run pytest` and `uv run ruff check .` pass.

## Notes
- Endpoint in `backend/src/backend/main.py` (or a small router module); use `check_database`
  from `backend/src/backend/db.py` behind a dependency so tests can override it.
- Why `127.0.0.1`: on Windows, `localhost` resolves to both `::1` and `127.0.0.1`. Each
  refused connection takes about 2 s, so a down-DB check takes about 4 s with `localhost` and
  about 2 s with `127.0.0.1` (found in the T-003 review, PR #3). Update `DEFAULT_URL` in
  `backend/tests/test_config.py` (test-writer) and the default in
  `backend/src/backend/config.py` and `backend/.env.example` (implementer). A developer's own
  `backend/.env` is not touched.
- Out of scope: frontend display of DB status, readiness checks beyond `SELECT 1`.

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
- 2026-11-27 orchestrator: added 127.0.0.1 default-URL criterion (human decision)
- 2026-11-27 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
