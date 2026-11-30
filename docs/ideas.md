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

## Retro F-004 – Upload .txt/.md files and manage the document list (2026-11-30)

1. **[process] Stop AI-review minor findings from getting lost** (effort: S)
   PR #23's AI review raised a **[minor]** (`Documents.tsx:24`: a fast double click on "Delete"
   sends two DELETEs before `disabled` re-renders). It was not fixed, and it appears nowhere
   else: not in the PR body's follow-ups, not in a `## Follow-ups` section of T-015 and not in
   its Log (the only line is "reviewer APPROVE after 0 fix round(s)"). That breaks step 6c of
   `/next-task`. The AI reviewer's "This is optional" wording probably made it read like a nit.
   PR #17's two AI minors were lost the same way, before step 6c existed: no Alembic commands
   in `CLAUDE.md`, and no lock in `run_migrations`. No F-004 task file has a `## Follow-ups`
   section, so `/retro` can't use that source.
   Next step: in `.claude/skills/next-task/SKILL.md` step 6c, add: "add one Log line per AI
   review: `AI review: <n> findings: #1 minor fixed | follow-up | invalid (reply)`. Severity is
   what the label says; words like 'optional' don't downgrade a minor". In the prompt of
   `.github/workflows/ai-review.yml`, add: "don't call a minor optional; if it's optional, it's
   a nit".

2. **[process] Have the planner spell out async interleavings for stateful UI** (effort: S)
   T-016 needed 2 fix rounds for interleavings the spec never mentioned. An upload could finish
   before the first list load (PR #24 round 1 minor), and an upload after a failed load hid the
   error (PR #24 AI review minor). PR #23 found two more: a double delete, and a second delete
   clearing the first one's error alert (`Documents.tsx:32`). Reviewers keep finding these
   after the code is written, so each one costs a round.
   Next step: in the Rules of `.claude/agents/planner.md`, add: "when several async actions
   write the same UI state (load, upload, delete), add acceptance criteria for: an action
   during the initial load, an action after a load failure, the same action triggered twice
   quickly, and two different actions in flight". Mirror it in `.claude/agents/test-writer.md`
   as an edge-case checklist.

3. **[product] Decide now how F-005 treats documents that already exist** (effort: S)
   F-005 says "Deleting a document deletes its chunks" and the list shows "indexed, 12 chunks"
   (`docs/FEATURES.md`). It will run into three things F-004 built in:
   - Every document uploaded before F-005 has no chunks.
   - `delete_document` (`backend/src/backend/documents.py:156`) uses a Core
     `delete(Document)`, which skips ORM cascades. A chunks table therefore needs a DB-level
     `ON DELETE CASCADE`, or the delete has to change.
   - F-005 will add fields to `DocumentOut`, but the naive→UTC fix lives only in
     `list_documents` (`documents.py:140-148`), not in `DocumentOut` (PR #21 nit). So on
     SQLite, `POST` returns its timestamp in a different shape.
   Next step: when running `/feature` for F-005, put these into the idea text: "index existing
   documents with a backfill (a migration or a startup job), or show them as 'not indexed'
   with a re-index action; give the chunks FK ON DELETE CASCADE; move the UTC normalization
   into a `DocumentOut` validator before adding fields".

4. **[code] Harden the Documents section's delete and error states** (effort: S)
   Reviewers already found four small gaps:
   - A double click on "Delete" can send two requests (PR #23 AI minor, see item 1). Fix: a
     `useRef` set of in-flight ids in `Documents.tsx`.
   - One shared `deleteError` gets cleared by a concurrent delete (PR #23 nit 4). Fix: key
     errors by id.
   - After "Could not load documents.", the only way to retry is a page reload (PR #24 round 3
     nit 2).
   - The old upload error stays visible after the user picks another file
     (`UploadForm.tsx:41`, PR #24 nit 3).
   Next step: `/feature Harden the document list: ignore repeated delete clicks while a delete
   is in flight, show delete errors per document, add a "Retry" button to the load error, and
   clear the upload error when a new file is chosen`.

5. **[code] Backend leftovers from T-011/T-012** (effort: S)
   - `CLAUDE.md` lists no Alembic commands (`uv run alembic upgrade head` / `check` /
     `revision --autogenerate`), although migrations are now core (PR #17 AI minor 1).
   - `backend/tests/migration_helpers.py`, and `raising=False` in `conftest.py:42` and
     `test_migrations_startup.py:24,41,58,72`, are hedging left over from the red phase. They
     would hide a rename of `run_migrations` (PR #17 nits 3/4).
   - `except IntegrityError` maps every integrity error to 409 (`documents.py:122`, PR #18
     round 3 nit).
   - No test asserts that `documents.id` is an identity column (PR #17 round 2 nit).
   Next step: `/feature Tidy the documents backend: Alembic commands in CLAUDE.md, drop
   migration_helpers.py and raising=False, map only the content_sha256 unique violation to 409,
   assert documents.id is an identity column`. This is one small task. The `CLAUDE.md` line
   can also be a direct docs commit by the human.

Not repeated here, but seen again in F-004: F-003 items 2 and 3 are still open. PR #23 nit 3
is another guard that no test can prove, and `frontend/src/api/documents.ts:43-66` duplicates
the fetch/JSON helpers of `health.ts`.

## Seen while adding auto-merge (2026-11-30)

1. **[process] git guard checks quoted text as if it were a command** (effort: S)
   `_check_simple` in `.claude/hooks/git_guard.py` re-parses every argument that contains
   whitespace and the letters `git`/`gh`, and the whole command fails to parse when a heredoc
   has an apostrophe. So harmless commands are blocked: `grep -c "gh pr merge" file`,
   `grep "git reset" docs/x.md`, `cat >> file <<EOF` with "don't" in the text. Recurse only
   into arguments of real nested shells (`bash -c`, `sh -c`, `eval`, `powershell -Command`),
   and treat heredoc bodies as data. Pre-existing; fails safe, but costs retries.

2. **[process] Re-check the merge policy on GitHub, not only in the local hook** (effort: M)
   The hook checks a low-risk PR when auto-merge is armed and blocks later pushes from Claude
   sessions, but anything outside a Claude session (another tool, the web UI) can still push
   to an armed branch. A required CI job that, on PRs with auto-merge enabled, re-runs
   `merge_policy` (risk/status on `main`, changed files) against the final diff would close
   this on GitHub's side. (Reviewer, PR #29, major 2, option b.)

3. **[process] Other merge paths the git guard doesn't gate** (effort: S)
   `gh api -X PUT repos/{owner}/{repo}/pulls/N/merge`, `gh api graphql` with
   `mergePullRequest` / `enablePullRequestAutoMerge`, and gh aliases (`gh alias set pm "pr
   merge"`, then `gh pm N --admin`) bypass `merge_policy`. Pre-existing, but now the hook is
   the only gate (the settings deny rule for `gh pr merge` is gone). Block `gh alias set`
   and `gh api` calls whose path or query mentions merge. (Reviewer, PR #29, minor 6.)

4. **[process] git config can redirect a push past the git guard** (effort: M)
   The guard reads the push destination from the refspec text, but git applies config on top:
   `git -c remote.origin.push=<src>:refs/heads/main push origin <src>`, the same via
   `GIT_CONFIG_COUNT/KEY_n/VALUE_n` env vars, `git -c alias.p=push p origin HEAD:main`, or
   persistent `git config remote.origin.push` / `alias.*` / `push.default=upstream` with
   `git branch -u origin/main`. Each pushes to `main` or to an armed task branch while the hook
   sees a harmless target (reviewer confirmed with `--dry-run`, PR #29 round 3, blocker 1).
   Pre-existing for `main`, and there are always more such corners. Decision (2026-11-30): the
   hooks guard against agent **mistakes**, not against an agent working around them; agents use
   the human's admin login, so local hooks can never be the last line. Real enforcement belongs
   on GitHub: idea 2 above (CI policy check) plus a ruleset without admin bypass for `main`.
   Cheap partial hardening if wanted: block `-c`/`--config-env` and `GIT_CONFIG_*`/`GIT_DIR`
   on `git push`, resolve git aliases, refuse pushes when a push refmap or
   `push.default=upstream` is configured.
