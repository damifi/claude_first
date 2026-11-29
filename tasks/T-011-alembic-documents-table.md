---
id: T-011
title: Add Alembic migrations and the documents table, applied on startup
feature: F-004
status: ready
area: backend
depends_on: []
---

## Goal
Introduce schema migrations (Alembic) and the first table, `documents`, so uploaded files can be
stored. Migrations run automatically at backend startup so dev, CI and Playwright get the schema
without extra steps.

## Acceptance criteria
- [ ] `uv run alembic upgrade head` (from `backend/`) creates the table `documents` with the
      columns from F-004 (`id`, `filename`, `content_type`, `size_bytes`, `content_sha256`,
      `content`, `uploaded_at`), a unique constraint on `content_sha256`, and `uploaded_at`
      defaulting to the current time; running it a second time is a no-op.
- [ ] Alembic reads the database URL from the app settings (`DATABASE_URL` / `backend/.env`),
      not from `alembic.ini`.
- [ ] A SQLAlchemy `Document` model maps the table; `uv run alembic check` reports no
      difference between the model and the migrated schema (integration test).
- [ ] On startup the lifespan calls `run_migrations(engine)` after `ensure_vector_extension`,
      with the engine from `get_engine()` (unit test with fakes, like the existing vector
      extension tests).
- [ ] If the database is unreachable at startup (`OperationalError`), the app logs a warning
      and still starts; other errors during migration stop startup (unit tests).
- [ ] Integration test (marked `integration`): after `run_migrations`, the `documents` table
      exists in the Compose DB with the expected columns.
- [ ] Existing unit tests still pass without touching the real database (tests entering
      `TestClient(app)` patch `run_migrations`).
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- `uv add alembic`. Suggested layout: `backend/alembic.ini` (CLI), migration environment in
  `backend/src/backend/migrations/` (`env.py`, `script.py.mako`, `versions/`), model + declarative
  `Base` in `backend/src/backend/models.py`, `run_migrations` in `backend/src/backend/db.py` or
  a small `migrations` helper building an `alembic.config.Config` programmatically
  (`script_location` resolved relative to the package, connection passed in via
  `config.attributes["connection"]`).
- Write the first revision by hand or autogenerate and review it; keep it readable.
- Type hints everywhere, including `env.py` and tests.
- This task changes the "integration tests are read-only" rule. Decided 2026-11-29 (F-004
  decision 1 and 2): integration tests and the startup migration may change the schema via
  Alembic and write rows, provided each test deletes what it creates; migrations run at startup.
  Record both decisions in `docs/PRODUCT.md`; change nothing else there.
- Out of scope: any endpoint, moving `CREATE EXTENSION vector` into a migration.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
