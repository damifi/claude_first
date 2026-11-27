# F-001: Local PostgreSQL + pgvector via Docker Compose, wired into the backend

## Goal
Provide the persistence foundation for the RAG pipeline (see `docs/PRODUCT.md`: vector store =
PostgreSQL + `pgvector`, run locally via Docker Compose). After this feature a developer can start
a local Postgres with the `vector` extension with one command, the backend reads its DB URL from
the environment, holds a connection pool, enables the `vector` extension, and reports DB
connectivity through a health endpoint.

## User-visible behavior
- `docker compose up -d` (run from the repo root) starts a PostgreSQL server with `pgvector`
  available. Data survives `docker compose down` / `up` (named volume) and is removed only by
  `docker compose down -v`. `docker compose ps` shows the service as `healthy` once it accepts
  connections.
- The backend reads `DATABASE_URL` from the process environment or from `backend/.env`.
  A committed `backend/.env.example` documents the variable with a value that matches the
  Compose defaults, so `cp .env.example .env` is enough for local dev.
- `GET /api/health` is unchanged (pure liveness: `200 {"status": "ok"}`, never touches the DB).
- New `GET /api/health/db`:
  - DB reachable → `200 {"database": "ok"}`
  - DB unreachable → `503 {"database": "unavailable"}` (returns within a few seconds, no stack
    trace in the body)
- On startup the backend runs `CREATE EXTENSION IF NOT EXISTS vector`. If the DB is not
  reachable at startup, the backend logs a warning and still starts (so the API and the
  non-DB tests work without Docker).

## Out of scope
- Any tables/schema for documents, chunks or embeddings; ingestion; the `pgvector` Python
  package (comes with the schema feature).
- Migrations tooling (see open questions).
- Frontend changes (e.g. showing DB status in the UI).
- Running Postgres in CI.
- Containerizing the backend or frontend.

## Technical approach
- **Compose** (`docker-compose.yml` at repo root): one service `db`, image
  `pgvector/pgvector:pg17` (pinned major), named volume for `/var/lib/postgresql/data`,
  healthcheck using `pg_isready`, host port configurable via `${POSTGRES_PORT:-5432}`.
  User/password/db name come from Compose variable interpolation with local-dev defaults
  (e.g. `${POSTGRES_USER:-app}`), so no root `.env` is required. These are dev-only credentials.
- **Config**: `pydantic-settings` `Settings` class in `backend/src/backend/config.py` with
  `database_url: str`, read from env and `backend/.env`. Default value = the Compose default URL,
  so a fresh clone works without a `.env`.
- **DB wiring (proposed default, see open questions)**: SQLAlchemy 2.x, **sync** engine with the
  psycopg 3 driver (`postgresql+psycopg://...`), in `backend/src/backend/db.py`:
  engine created lazily from settings (with `pool_pre_ping` and a short `connect_timeout`),
  a `sessionmaker`, a FastAPI dependency `get_session()` yielding a session, and a
  `check_database(engine) -> bool` helper that runs `SELECT 1`.
  Reason for sync: simpler to learn and test; fastembed is CPU-bound sync code anyway; FastAPI
  runs sync endpoints/dependencies in a thread pool.
- **Extension**: `ensure_vector_extension(engine)` executed from the FastAPI lifespan.
  Not via `docker-entrypoint-initdb.d`, because init scripts only run on an empty volume.
- **Test strategy (decision proposed by this feature)**:
  - *Unit tests* (default, no Docker needed): use FastAPI dependency overrides / fakes or an
    unreachable URL; never require a live DB.
  - *Integration tests* are marked `@pytest.mark.integration`. A fixture in
    `backend/tests/conftest.py` tries to connect to `DATABASE_URL` (short timeout) and
    **skips** integration tests with a clear reason when the DB is unreachable.
    `uv run pytest` therefore stays green without Docker; with `docker compose up -d` the same
    command runs the integration tests too. `uv run pytest -m "not integration"` runs only
    unit tests.
  - Integration tests in this feature are read-only (`SELECT 1`, checking `pg_extension`) apart
    from the idempotent `CREATE EXTENSION IF NOT EXISTS`. No test drops or truncates anything.
  - The task introducing this records the decision in `docs/PRODUCT.md` and the Compose /
    integration-test commands in `CLAUDE.md`.

## Risks
- Port 5432 already used by a native Windows Postgres install → mitigated by `POSTGRES_PORT`.
- Docker Desktop not running → backend must start and unit tests must pass anyway (covered by
  the design above).
- `CREATE EXTENSION` needs sufficient privileges; fine with the Compose superuser, but would
  fail against a restricted DB (log clearly).
- Integration tests silently skipped forever if nobody starts Docker → skip reason must be
  visible in pytest output (`-rs`).
- psycopg 3 binary wheels on Windows / Python 3.13: use `psycopg[binary]`.

## Open questions (need a human decision; tasks assume the proposed default)
1. **Sync vs async driver.** Proposed: sync SQLAlchemy + psycopg 3. Alternative: async
   SQLAlchemy (`postgresql+psycopg` async or `asyncpg`). Switching later touches `db.py` and
   dependencies only.
2. **SQLAlchemy vs raw psycopg.** Proposed: SQLAlchemy 2.x Core/ORM (pairs well with Alembic and
   the `pgvector` SQLAlchemy type). Alternative: raw psycopg 3 with hand-written SQL.
3. **Migrations (Alembic) now or later.** Proposed: later, introduced together with the first
   real schema (documents/chunks). At that point the `CREATE EXTENSION` step could move into the
   first migration.
4. **Health endpoint shape.** Proposed: keep `/api/health` as liveness and add
   `/api/health/db` (503 when DB down). Alternative: extend `/api/health` with a `database`
   field (would change the existing contract/test).
5. **Postgres major version.** Proposed `pg17` image tag; confirm or choose another.
6. **Separate test database?** Proposed: not now (tests are read-only). Needed once schema tests
   write data.
