# Roadmap

Goal of this project: learn AI engineering by building a Personal Knowledge Q&A app (RAG)
almost entirely with AI agents, and grow the agent setup from "human-gated pipeline" to
"runs on its own", then extract it as a reusable plugin.

Status as of 2026-11-29. Update this file when a phase item is finished or a decision is made.

## Phase 1 – Foundation ✅
Repo + GitHub (private), backend (FastAPI/uv) and frontend (React/Vite) scaffold, `CLAUDE.md`,
project permissions, local tooling (git, gh, Node, uv, Docker Desktop/WSL).

## Phase 2 – Agents + task board ✅ (one gap)
- Subagents: planner, test-writer, implementer, reviewer (`.claude/agents/`).
- Orchestrator = main session driven by skills: `/feature`, `/next-task`, `/board`, `/retro`, `/learn`
  (subagents cannot spawn subagents, so the orchestrator is not an agent file).
- File-based board in `tasks/`; in-flight status derived from branches/PRs (no sync commits).
- Validated with F-001 (pgvector infra, T-001..T-005).
- Lessons from the first run: the orchestrator edited code itself and a prefix deny rule was
  bypassed (`git reset -q --hard`). Fixed by stricter skill rules and a broader deny list;
  real enforcement follows in phase 3.
- Frontend test runner (Vitest + RTL) and Prettier added via F-002.
- Pipeline improvements (2026-11-29): structured reviewer report (criteria table, severities,
  red→green check, "what I checked") posted verbatim as PR comments; test-writer adds edge and
  error cases; skipped tests don't count as passing; new **retro** agent + `/retro` skill
  writing ≤5 ideas to `docs/ideas.md`.
- Review policy tightened after PR #10: minor findings are fixed by default (only nits and
  out-of-scope minors become follow-ups); a criterion no test actually proves is at least major.

## Phase 3 – Harness (enforced safety net) ⏳ next
In this order:
1. **CI** (GitHub Actions): backend lint + tests incl. Postgres/pgvector service container,
   frontend lint, tests, build.
2. **Hooks**: auto-format after edits (PostToolUse); PreToolUse git-safety hook (block
   reset/merge/rebase/push to main in any form); main session may only edit `tasks/`.
3. **AI review in CI** on every PR, independent of the session that wrote the code.
   Also: test coverage report (e.g. `pytest-cov`).
5. **E2E tests with Playwright** (in CI), so UI criteria no longer need a manual check
   (mock `/api/*` with route interception for failure cases). Optionally an e2e-tester agent
   with a browser (Playwright MCP) for exploratory checks and screenshots in the PR.
4. **Branch protection / rulesets on `main`** (PR + green checks required).
   Open decision: private repo on a free plan may not support this → make the repo public
   or use GitHub Pro.

## Phase 4 – Autonomy ⬜
- Parallel work: git worktree per task, separate test DB per worktree, claim a task by pushing
  its branch immediately, planner marks independent tasks.
- Auto-merge via `gh pr merge --auto` (GitHub merges only when required checks pass);
  only for tasks labeled low-risk, others stay human-merged.
- Unattended runs: `/loop /next-task`, scheduled cloud runs, then an own orchestrator with the
  Claude Agent SDK / headless `claude -p`.
- Guardrails: max tasks per run, stop after repeated failures, notifications, kill switch
  (e.g. `tasks/PAUSE`).
- Optional: GitHub Issues + Projects as the board (via MCP), `Closes #n` in PRs.
- The human keeps approving **plans** (what to build); the system handles the rest.

## Phase 5 – Reuse ⬜
Extract agents, skills and hooks into a Claude Code plugin (own repo + marketplace) once the
prompts are stable. Agents must stay stack-agnostic (read commands from `CLAUDE.md`).
Add an `init-board` skill to bootstrap new projects; test on a second small project.

## Product features
| Feature | Status |
|---|---|
| F-001 Local PostgreSQL + pgvector, wired into the backend | ✅ done |
| F-002 Frontend tests (Vitest + RTL) + Prettier | ✅ done |
| Document upload → chunk → embed (fastembed) → store; list/delete in UI | next after phase 3 |
| Ask questions with streamed, cited answers (LLM behind `LLMProvider` interface) | later; LLM choice open |
| **Evals**: golden question set, retrieval and answer quality metrics, LLM-as-judge | right after the Q&A feature |

## Working agreements
- `/clear` (or a fresh session) before every `/next-task`; state lives in files and on GitHub.
- The human pushes `main`, merges PRs and commits changes to `.claude/settings.json`.
- Changes to the pipeline itself (skills, agents, hooks, CI) are done together in a session,
  not via `/feature`.
