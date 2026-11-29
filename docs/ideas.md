# Ideas

Triage list for the human: improvement suggestions from retros; pick what to act on, delete the rest.

## Retro F-003 – Minimal app shell with backend/database health status (2026-11-29)

1. **[process] Handle `manual:` criteria explicitly in /next-task** (effort: S)
   The skill says "tick the acceptance-criteria checkboxes" (`.claude/skills/next-task/SKILL.md`,
   step 6) without excluding `manual:` ones, so the orchestrator ticked T-010's manual criterion
   unverified and had to untick it in a second commit. Then step 7 ("Then switch back to `main`")
   left the human looking at the old header on `main`, and nothing told them the check also needs
   the backend dev server (they first saw `Backend: unreachable`). T-010's manual criterion is
   still unticked on `main` (`tasks/T-010-status-indicator-in-header.md`, log line "human to
   confirm in the running app").
   Next step: edit `.claude/skills/next-task/SKILL.md`: step 6 "tick only criteria proven by
   tests or the review; leave `manual:` criteria unticked and list them in the PR body under
   'Manual check (human)'"; step 7 "if the task has `manual:` criteria, give a ready-to-run
   recipe: `git switch task/<id>-<slug>`, which servers to start (`docker compose up -d`,
   backend `uv run fastapi dev ...`, `npm run dev`), the URL and what to expect; then switch
   back to `main` and say so". Optionally let the planner write the setup into the `manual:`
   line itself (`.claude/agents/planner.md`, Rules).

2. **[process] Make "can this test fail?" part of the red phase and the review** (effort: S)
   T-010 criterion 7 ("causes no state update after unmount") was not observable: React 19
   silently drops setState after unmount, so the first test passed with or without the
   `signal.aborted` guard (PR #10 review round 1, finding 1). It cost a fix round, and the fix
   only became trustworthy because the test-writer temporarily removed the guard and showed the
   test fails. Neither the planner nor the test-writer prompt asks this question today.
   Next step: (a) `.claude/agents/test-writer.md` Process: "for every test, name the
   implementation behavior whose absence makes it fail; if a criterion can't be observed through
   a public interface, report that instead of writing a test that can't fail". (b) Same file,
   Rules: "in a fix round you may temporarily remove one production line to prove a test fails
   without it; restore it and show `git diff -- <production files>` is empty". (c)
   `.claude/agents/planner.md` Rules: criteria about absence of side effects must name an
   observable outcome (e.g. "late results of an aborted request don't change the display").

3. **[code] Shared frontend API helper before the document features** (effort: S)
   `frontend/src/api/health.ts:43-65` contains a private `get()` (fetch + abort + tolerant JSON
   parse, never throws) and `field()` body check. Upload, list/delete and ask (PRODUCT.md items
   1-3) will each need the same thing plus POST/DELETE and error bodies; without a shared helper
   each planner run will reinvent it. While there, fix the two carried-over nits: `get()` parses
   the body for statuses it ignores (PR #9 nit 1), and `StatusIndicator.tsx:10-15` stores the
   display string `'checking…'` as state instead of a sentinel (PR #10, both rounds).
   Next step: let the planner of the first document feature include a task "extract
   `src/api/client.ts` from `health.ts`", or `/feature Extract a shared frontend fetch helper
   from src/api/health.ts and use a 'checking' sentinel in StatusIndicator`.

4. **[process] Keep ROADMAP.md's feature table current** (effort: S)
   `docs/ROADMAP.md` "Product features" lists F-001 and F-002 but not F-003, although it is done
   on `main`. No agent or skill owns this file (planner writes only `docs/features/` and
   `tasks/`; the orchestrator only `tasks/`), so it drifts after every feature.
   Next step: in `.claude/skills/feature/SKILL.md` let the planning commit add a row
   `F-<NNN> <title> | planned` to ROADMAP.md, and in `.claude/skills/retro/SKILL.md` step 5
   allow flipping that row to "done" in the `docs: retro` commit.

5. **[code] Make the StrictMode stale-result test independent of async hop count** (effort: S)
   `frontend/src/components/StatusIndicator.test.tsx:268-273` waits a single `setTimeout(0)`
   for the late responses to settle; if `health.ts` gains another `await` (likely when item 3
   lands), the test would pass even without the guard (PR #10 round 2, nit 1). The test is the
   only proof of the `signal.aborted` guard, so silently losing it is worth avoiding.
   Next step: do it in the same task as item 3: await the stale `fetchXStatus` promises (or
   flush with `vi.waitFor` on a settled flag) before asserting.
