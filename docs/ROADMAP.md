# Roadmap

Goal of this project: learn AI engineering by building a Personal Knowledge Q&A app (RAG)
almost entirely with AI agents, and grow the agent setup from "human-gated pipeline" to
"runs on its own", then extract it as a reusable plugin.

Status as of 2026-11-30. Update this file when a phase item is finished or a decision is made.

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

## Phase 3 – Harness (enforced safety net) ✅
In this order:
1. **CI** (GitHub Actions) ✅: `.github/workflows/ci.yml` – backend lint, format check, tests
   incl. Postgres/pgvector service container (`REQUIRE_DB=1`: integration tests fail instead of
   skip), frontend lint, format check, tests, build.
2. **Hooks** ✅: `.claude/hooks/` – auto-format after edits (PostToolUse); PreToolUse
   git-safety hook (reset/merge/rebase/stash/force/push to main in any form, incl. `bash -c`,
   `-C`, chained commands); edit guard: on `task/*` branches the main session may only edit
   `tasks/` (scoped to task branches so `/learn` and pipeline sessions still work). Guards fail
   closed. Known gaps: file edits via Bash (`sed -i`, heredocs) and git aliases are not covered.
3. **AI review in CI** ✅ (2026-11-29): `.github/workflows/ai-review.yml` runs
   `anthropics/claude-code-action@v1` (Sonnet, subscription token) once per non-draft PR
   (not on every push, to save Pro usage; `ai-review` label for another pass),
   independent of the session that wrote the code: inline comments + one summary comment with
   an advisory verdict, read-only tools only. Not a required check (LLM verdicts aren't
   deterministic enough to gate merges). Coverage: `pytest-cov` and `@vitest/coverage-v8`,
   tables in the CI job summaries, no threshold yet.
5. **E2E tests with Playwright** ✅ (2026-11-29): `frontend/e2e/`, `npm run e2e`, CI job `e2e`
   (Chromium, real backend + Postgres service, trace/screenshots as artifact on failure);
   test-writer picks Playwright for user-flow criteria. Exploratory e2e agent: deferred until
   F-004 shows whether it's worth it. Original plan:
   E2E tests in CI, so UI criteria no longer need a manual check
   (mock `/api/*` with route interception for failure cases). Optionally an e2e-tester agent
   with a browser (Playwright MCP) for exploratory checks and screenshots in the PR.
4. **Branch protection / rulesets on `main`** ✅ (2026-11-29): repo made public; ruleset
   "main protection" requires a PR with green `backend`, `frontend` and `e2e` checks (0 approvals),
   blocks force-push and deletion. Repo admins may bypass (for the human's direct docs commits);
   agents share the human's login, so the git-safety hook must stop them from pushing `main`.

## Phase 4 – Autonomy 🟡
- Parallel work: git worktree per task, separate test DB per worktree, claim a task by pushing
  its branch immediately, planner marks independent tasks.
- Auto-merge via `gh pr merge --auto` (GitHub merges only when required checks pass);
  only for tasks labeled low-risk, others stay human-merged. ✅ (2026-11-30): task field
  `risk: low | normal` (planner proposes, human approves); `/next-task` step 6d arms
  `--auto --squash --match-head-commit <sha>` after review, CI and AI review are settled;
  `merge_policy.py` in the git-safety hook enforces it (risk + `status: ready` read from a
  fetched `main`, only app code/tests changed incl. renames, head sha matches, no
  `--admin`/`--repo`/`GH_REPO`, no push to a branch while its PR is armed, in any refspec
  spelling). Repo setting "Allow auto-merge" must be on. Arming still asks for permission
  unless the session runs in auto mode (relevant for unattended runs). Trigger: the human had
  stopped reading PRs before merging, so the manual merge was no real gate. Open gaps:
  `docs/ideas.md` ("Seen while adding auto-merge").
- Unattended runs: `/loop /next-task`, scheduled cloud runs, then an own orchestrator with the
  Claude Agent SDK / headless `claude -p`.
- Guardrails: max tasks per run, stop after repeated failures, notifications, kill switch
  (e.g. `tasks/PAUSE`).
- Optional: GitHub Issues + Projects as the board (via MCP), `Closes #n` in PRs.
- The human keeps approving **plans** (what to build); the system handles the rest.

## Phase 5 – Reuse ⬜
Goal: use this setup as the base for my own future projects (new features, new repos), the
way a company builds internal tooling. Nothing is published publicly: a Claude Code
"marketplace" is just a git repo and can be private.

Start only when the agents and skills haven't changed for ~2 features.

**5a – Private plugin + bootstrap**
- Extract agents, skills and hooks into a **private plugin repo** (its own private
  marketplace), installed with `/plugin install` and updated centrally.
- Agents stay stack-agnostic: they read commands and conventions from `CLAUDE.md`.
- A plugin can't carry per-project files, so add a **bootstrap** (`/init-project` skill or a
  template repo) that creates them: `CLAUDE.md` skeleton, `tasks/README.md`, `docs/` skeleton
  (PRODUCT, FEATURES, ROADMAP, LEARNINGS), CI workflow, `.claude/settings.json` permissions.
- Then remove the copies from this repo and install the plugin here too.

**5b – Own orchestrator software (internal platform)**
- A new project, **started with the 5a bootstrap and built by this pipeline**.
- Built on the Claude Agent SDK. It does **not** replace Claude Code; it adds what Claude Code
  doesn't cover:
  - one view across several repos/projects (boards, open PRs, blocked tasks)
  - unattended runs: scheduling, a queue, parallel worktrees (continues phase 4)
  - metrics: cost per task, review rounds, rejection reasons, success rate per agent
- This is the strongest AI-engineering portfolio piece: it's what companies are building
  internally right now.

## Product features
The feature path (what, why, order, glossary) lives in `docs/FEATURES.md`.
The LLM provider must be decided before the Q&A feature (F-007).

## Working agreements
- `/clear` (or a fresh session) before every `/next-task`; state lives in files and on GitHub.
- The human pushes `main`, merges PRs and commits changes to `.claude/settings.json`.
- Changes to the pipeline itself (skills, agents, hooks, CI) are done together in a session,
  not via `/feature`.
