#!/usr/bin/env bash
# Run the backend test suite against a new, empty database, like CI does, then drop it.
# Catches tests that only pass because the long-lived Compose DB already has schema or data.
# Needs the Compose DB running (`docker compose up -d`). Your data in it is not touched.
# Usage (from the repo root): scripts/pytest-fresh-db.sh [extra pytest args]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/docker-compose.yml")
PG_USER="${POSTGRES_USER:-app}"
PG_PASSWORD="${POSTGRES_PASSWORD:-app}"
PG_PORT="${POSTGRES_PORT:-5432}"
DB="fresh_$(date +%s)_$$"

"${COMPOSE[@]}" exec -T db createdb -U "$PG_USER" "$DB"
trap '"${COMPOSE[@]}" exec -T db dropdb -U "$PG_USER" --if-exists "$DB"' EXIT

cd "$ROOT/backend"
DATABASE_URL="postgresql+psycopg://$PG_USER:$PG_PASSWORD@127.0.0.1:$PG_PORT/$DB" \
  REQUIRE_DB=1 uv run pytest "$@"
