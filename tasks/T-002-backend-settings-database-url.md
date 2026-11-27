---
id: T-002
title: Add backend settings with DATABASE_URL from env and .env
feature: F-001
status: done
area: backend
depends_on: []
branch: task/T-002-backend-settings-database-url
pr: https://github.com/damifi/claude_first/pull/2
---

## Goal
Give the backend a typed configuration object that reads `DATABASE_URL` from the environment or
`backend/.env`, with a committed `.env.example`.

## Acceptance criteria
- [x] A settings object exposes `database_url`; when no env var and no `.env` are present it
      equals the documented local-dev default matching the Compose defaults
      (`postgresql+psycopg://app:app@localhost:5432/app` unless T-001 chose different values).
- [x] When the environment variable `DATABASE_URL` is set, `database_url` returns that value.
- [x] When a `.env` file containing `DATABASE_URL=...` is used and no env var is set,
      `database_url` returns the value from the file.
- [x] An environment variable takes precedence over the `.env` file.
- [x] `backend/.env.example` exists, is committed, and contains `DATABASE_URL` with the default
      value and a short comment.
- [x] Tests do not depend on a developer's real `backend/.env` (they isolate env/files, e.g. via
      `monkeypatch` and `tmp_path`).
- [x] `uv run pytest` and `uv run ruff check .` pass.

## Notes
- Add dependency with `uv add pydantic-settings` (run in `backend/`).
- Suggested file: `backend/src/backend/config.py` with a `Settings(BaseSettings)` class and a
  cached `get_settings()` accessor (usable as a FastAPI dependency later). Make it possible to
  construct settings with a custom `_env_file` in tests.
- `.gitignore` already ignores `.env` and allows `.env.example`.
- Out of scope: DB engine/connection code (T-003), other settings.

## Log
- 2026-11-27 planner: created
- 2026-11-27 orchestrator: approved by human
- 2026-11-27 orchestrator: started on task/T-002-backend-settings-database-url
- 2026-11-27 orchestrator: tests+impl done, reviewer APPROVE (round 1); PR opened
- 2026-11-27 orchestrator: PR #2 merged; marked done
