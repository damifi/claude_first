---
id: T-003
title: Wire SQLAlchemy engine/session and integration-test setup
feature: F-001
status: done
area: backend
depends_on: [T-001, T-002]
branch: null
pr: null
---

## Goal
Provide a reusable DB engine, session dependency and connectivity check, plus a pytest setup in
which integration tests run against the Compose DB when available and are skipped otherwise.

## Acceptance criteria
- [x] `check_database(engine)` returns `False` (does not raise) for an engine pointing at an
      unreachable host/port, and returns within 5 seconds.
- [x] The engine is built from `Settings.database_url` (unit test: a settings object with a
      given URL yields an engine whose URL matches, without connecting).
- [x] A FastAPI dependency `get_session()` yields a SQLAlchemy `Session` and closes it afterwards
      (unit test with a fake/overridden engine or sessionmaker; no live DB).
- [x] Pytest marker `integration` is registered (no "unknown marker" warning).
- [x] Tests marked `integration` are skipped with a visible reason (e.g. "database not
      reachable at <host:port>") when the DB is not reachable; `uv run pytest` passes without
      Docker running.
- [x] Integration test: with the Compose DB running, `check_database(engine)` returns `True`
      and `SELECT 1` via a session returns `1`.
- [x] `uv run pytest -m "not integration"` runs only unit tests.
- [x] `docs/PRODUCT.md` records the decisions: sync SQLAlchemy 2.x + psycopg 3, and the
      unit/integration test strategy (unless the human decided otherwise on F-001's open
      questions). `CLAUDE.md` Commands mention how to run integration tests.
- [x] `uv run pytest` and `uv run ruff check .` pass.

## Notes
- Deps: `uv add sqlalchemy "psycopg[binary]"`.
- Suggested file: `backend/src/backend/db.py`. Create the engine lazily (not at import time) so
  importing `backend.main` never connects. Use `pool_pre_ping=True` and
  `connect_args={"connect_timeout": 2}` (or similar) so failures are fast.
- Skip logic lives in `backend/tests/conftest.py` (e.g. a session-scoped fixture probing the DB
  once, plus `pytest_collection_modifyitems` or an autouse fixture applying the skip to
  `integration`-marked tests). Register the marker in `pyproject.toml`
  `[tool.pytest.ini_options]`.
- Integration tests must be read-only; never drop/truncate.
- Out of scope: health endpoint (T-004), vector extension (T-005), any tables, Alembic.

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
- 2026-11-27 orchestrator: implemented; reviewer APPROVE after 1 fix round(s)
