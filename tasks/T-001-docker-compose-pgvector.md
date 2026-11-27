---
id: T-001
title: Add Docker Compose service for PostgreSQL with pgvector
feature: F-001
status: done
area: infra
depends_on: []
branch: task/T-001-docker-compose-pgvector
pr: https://github.com/damifi/claude_first/pull/1
---

## Goal
Let a developer start a local PostgreSQL with `pgvector` available using one command, with
persistent data and a healthcheck.

## Acceptance criteria
- [x] `docker compose config` (run from repo root) succeeds and shows exactly one service `db`
      using image `pgvector/pgvector:pg17`.
- [x] The `db` service mounts a named volume at `/var/lib/postgresql/data`.
- [x] The `db` service has a healthcheck based on `pg_isready`.
- [x] Host port, user, password and database name are overridable via `POSTGRES_PORT`,
      `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` with working local-dev defaults
      (no root `.env` required).
- [x] manual: `docker compose up -d` → `docker compose ps` shows `db` as `healthy` within ~30 s.
- [x] manual: `docker compose exec db psql -U <user> -d <db> -c "CREATE EXTENSION IF NOT EXISTS vector;"`
      succeeds (proves the extension is available in the image).
- [x] manual: data created in the DB survives `docker compose down` + `docker compose up -d`.
- [x] `CLAUDE.md` documents how to start/stop the DB (`docker compose up -d`, `docker compose down`,
      `docker compose down -v` to wipe data).

## Notes
- File: `docker-compose.yml` at repo root. No `version:` key (obsolete in Compose v2).
- Defaults must match the default `DATABASE_URL` planned in T-002, e.g. user/password/db `app`,
  port 5432 → `postgresql+psycopg://app:app@localhost:5432/app`. Coordinate the exact values.
- Do not use `docker-entrypoint-initdb.d` for the extension; the backend enables it (T-005).
- Out of scope: backend code, containerizing backend/frontend, CI.

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
- 2026-11-27 orchestrator: started on task/T-001-docker-compose-pgvector
- 2026-11-27 orchestrator: tests+impl done, reviewer APPROVE (round 1, nits fixed); PR opened
- 2026-11-27 orchestrator: PR #1 merged; marked done
