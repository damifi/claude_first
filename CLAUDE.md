# CLAUDE.md

Project guide for Claude Code and its subagents. Keep it short and current.

## Project
Learning project: a Personal Knowledge Q&A web app (RAG), built by AI agents.
Do not invent product features without a task.

## Layout
- `backend/`  – Python 3.13 + FastAPI. Package code in `backend/src/backend/`, tests in `backend/tests/`.
- `frontend/` – React 19 + TypeScript + Vite. Source in `frontend/src/`.
- `samples/` – example upload files (valid and one per error case) for manual testing; see its README.
- The Vite dev server proxies `/api/*` to the backend on `http://localhost:8000`.
  All backend routes live under `/api`.

## Commands
Run backend commands from `backend/`, frontend commands from `frontend/`.

| Task | Backend (`backend/`) | Frontend (`frontend/`) |
|---|---|---|
| Install deps | `uv sync` | `npm install` |
| Dev server | `uv run fastapi dev src/backend/main.py` | `npm run dev` |
| Tests | `uv run pytest` | `npm test` (Vitest) |
| Coverage | `uv run pytest --cov` | `npm run test:coverage` |
| E2E (Playwright) | – | `npm run e2e` (starts backend + Vite; needs the DB) |
| Lint | `uv run ruff check .` | `npm run lint` (oxlint) |
| Format | `uv run ruff format .` | `npm run format` (check only: `npm run format:check`) |
| Build / typecheck | – | `npm run build` |

Frontend test files live next to the code as `src/**/*.test.tsx`. Playwright E2E tests live in
`frontend/e2e/*.spec.ts` and run against the real stack (Vite → FastAPI → Postgres); failure
states are simulated with `page.route`. First run: `npx playwright install chromium`.

Integration tests (`@pytest.mark.integration`) need the DB: `docker compose up -d` (repo root),
then `uv run pytest`. They are skipped if the DB is down; `uv run pytest -m "not integration"`
runs unit tests only. With `REQUIRE_DB=1` an unreachable DB fails the run instead (CI sets this).
CI starts from an empty DB; `scripts/pytest-fresh-db.sh` (repo root, Git Bash) does the same
locally: it runs the backend suite on a throwaway empty database and drops it afterwards.

CI (`.github/workflows/ci.yml`) runs on every PR and push to `main`: backend lint, format check,
tests incl. integration (Postgres/pgvector service container); frontend lint, format check,
tests, build; e2e (Playwright, Chromium, real backend + DB; trace/screenshots uploaded as an
artifact on failure). Coverage tables land in each job's summary (report only, no threshold).
A PR is only done when CI is green.

AI review (`.github/workflows/ai-review.yml`): once per non-draft PR (opened / reopened / ready
for review, not on every push), Claude reviews the diff independently and posts inline comments
plus one summary comment (updated on re-runs). Another pass: add the `ai-review` label.
Advisory: it never blocks a merge. Needs the `CLAUDE_CODE_OAUTH_TOKEN` repo secret.

Add Python deps with `uv add <pkg>` (dev: `uv add --dev <pkg>`). Never use pip directly.

## Database
PostgreSQL 17 + pgvector via `docker-compose.yml` (service `db`). Run from the repo root:
- `docker compose up -d` – start (defaults: user/password/db `app`/`app`/`app`, port 5432;
  override with `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`)
- `docker compose down` – stop, keep data (named volume `pgdata`)
- `docker compose down -v` – stop and **wipe all data**

## Conventions
- Type hints everywhere in Python, including tests (fixtures and test functions, e.g. `-> None`);
  Pydantic models for request/response bodies.
- Every change must keep lint, tests and the frontend build green.
- New backend behavior needs a pytest test.
- Secrets go in `.env` (git-ignored). Never commit keys.

## Environment
- Windows 11. Shells: PowerShell and Git Bash. Prefer forward slashes in paths in code.

## Product
See `docs/PRODUCT.md` for the vision and technical decisions (Personal Knowledge Q&A / RAG).
Feature specs live in `docs/features/`. Phases and current status: `docs/ROADMAP.md`.

## Agent workflow
Work is planned and executed through a file-based task board in `tasks/` (format: `tasks/README.md`).
- `/feature <idea>` – the **planner** subagent writes a spec + tasks; the human approves.
- `/next-task [id]` – the main session orchestrates **test-writer** → **implementer** →
  **reviewer** on a `task/<id>-<slug>` branch and opens a PR. The human merges, except
  `risk: low` tasks, which get GitHub auto-merge (see `tasks/README.md`, "Risk").
- `/board` – read-only board: task files plus live branch/PR state from GitHub.
- `/retro <feature>` – the **retro** subagent proposes ≤5 improvements (code, product, process)
  into `docs/ideas.md` for the human to triage.
- `/learn <F-NNN|phase-N|check>` – self-check questions on new concepts, or review the user's
  answers, in `docs/LEARNINGS.md`. The answers there are the user's own words: never edit them.

Rules for all agents:
- Never merge PRs by hand, push to `main`, or force-push. Only exception: arming
  auto-merge for a `risk: low` task (`gh pr merge <n> --auto --squash --match-head-commit <sha>`,
  step 6d of `/next-task`).
- Never weaken or skip tests to make them pass.
- Stay within the task's scope; record new decisions in `docs/PRODUCT.md`.

Hooks in `.claude/hooks/` (Python, stdlib only; wired up in `.claude/settings.json`) enforce this:
- `git_guard.py` blocks reset/merge/rebase, non-`--ff-only` pulls, stash, force pushes and any push
  to `main`, plus `gh pr merge` except `--auto --squash` on a low-risk task PR and pushes to a
  task branch whose PR has auto-merge armed (`merge_policy.py`: risk and status read from the
  task file on `main`, only app code/tests changed; `--admin` never). If blocked, don't look
  for a workaround: report it to the human.
- `edit_guard.py`: on a `task/*` branch the main session may only edit `tasks/`; code goes through
  the subagents.
- `auto_format.py` formats every edited file (ruff / prettier).
Hook tests: from `backend/`, `uv run pytest ../.claude/hooks` (also run in CI).
