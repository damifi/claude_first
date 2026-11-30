---
name: next-task
description: Pick the next ready task from the board and drive it through test-writer, implementer and reviewer subagents to an open pull request. Use when the user wants work done on the board.
argument-hint: "[task id, e.g. T-003]"
disable-model-invocation: true
---

# /next-task – implement one task end-to-end

You are the **orchestrator** in the main session. You coordinate; the subagents do the work.
Requested task (optional): $ARGUMENTS

## 1. Pick the task
- Make sure the working tree is clean and you are on an up-to-date `main`
  (`git status`, `git switch main`, `git pull --ff-only`, `git fetch --prune`). If the tree
  isn't clean or the fast-forward fails, stop and tell the user. Never reset, merge or rebase.
- Task files on `main` only store `backlog`, `ready`, `blocked` and `done`. Work in flight is
  derived, so first collect it:
  - open PRs: `gh pr list --state open --json number,headRefName,url`
  - task branches: `git branch -r --list 'origin/task/*'` and `git branch --list 'task/*'`
- If a task id was given, use it. Otherwise choose the lowest-numbered task with
  `status: ready` whose `depends_on` tasks are all `done` **on `main`**, and which has **no**
  open PR and **no** `task/<id>-*` branch (otherwise it is already being worked on).
- If none qualifies, report the board state (as `/board` would) and stop.

## 2. Start
- Create branch `task/<id>-<slug>` (slug from the task file name). Do not change the task file
  yet: the branch itself marks the task as in progress.

## 3. Red – tests first
Start the database first (`docker compose up -d` from the repo root; check with
`docker compose ps`) so integration tests run in every step. Skipped tests prove nothing.
Delegate to **test-writer** with the task file path. Verify from its report that the new tests
exist and fail for the right reason. If it reports missing test infrastructure, block the task
(see "Blocking" below) and stop.
Commit: `test(<id>): <summary>`.

## 4. Green – implement
Delegate to **implementer** with the task file path. Verify all checks are green by running
them yourself (see `CLAUDE.md`). If the task touches the backend, also run
`scripts/pytest-fresh-db.sh` (repo root): it runs the suite on a new, empty database like CI,
so tests that only pass thanks to schema or data in the long-lived Compose DB fail here, not
in CI. Commit: `feat(<id>): <summary>` (or `fix`/`chore` as fitting).

## 5. Review loop (max 2 rounds of fixes)
Delegate to **reviewer** with the task file path and branch name. Keep each review report
**verbatim** (you post them on the PR in step 6); never shorten or rewrite them.
- Any **blocker, major or minor** finding (whatever the verdict) → send all of them to the
  agent that owns the files (**test-writer** for test files, **implementer** for everything
  else). Re-run checks, commit `fix(<id>): address review`, and review again. Don't judge
  whether a minor finding is "worth it" and don't ask the user: minor findings are fixed by
  default. Exception: minor findings the reviewer marked "out of scope → follow-up".
- Only **nits** and out-of-scope minor findings are not sent for fixing. They are listed in
  the PR body as follow-ups (they are also in the posted review).
- `Verdict: APPROVE` with no remaining blocker, major or in-scope minor finding → continue.
- If the fix-round budget is used up and only minor findings remain, open the PR anyway and
  list them as follow-ups. Blocker or major findings left → block the task (below).
- **Every change after a review needs a new review.** The PR is only opened for code exactly
  as the reviewer last approved it (plus task-file bookkeeping).
- Blocker or major findings still open after 2 fix rounds → block the task (see "Blocking"),
  log the open findings, stop and ask the user for guidance.

## 6. Pull request
- One bookkeeping commit on the task branch: tick the acceptance-criteria checkboxes, set
  `status: done`, add a log line (`- <date> orchestrator: implemented; reviewer APPROVE after
  <n> fix round(s)`). Commit `chore(<id>): mark done`. The status becomes true on `main` when
  the PR is merged, so no follow-up commit on `main` is ever needed.
- In the same commit, record every **unfixed minor finding** (out of scope, or left after the
  fix-round budget) in a `## Follow-ups` section of the task file, above `## Log`: one line
  each, `- [minor] <file>: <problem> (review round <n> | AI review)`. Minor findings are real
  issues, so they must outlive the PR; `/retro` reads them from the task files. Nits are not
  recorded here: they stay in the PR body and the posted reviews.
- Push the branch, always naming it explicitly (`git push -u origin <branch>`; a bare
  `git push` is denied), and open a PR with `gh pr create`: title `<id>: <title>`, body with
  goal, criteria checklist, summary of changes, review rounds and final verdict, open
  follow-ups (unfixed minor findings and nits), new dependencies, and the task's risk
  (`Risk: low → auto-merge once CI is green` or `Risk: normal → human merge`).
- Post **every review report** of this task as a PR comment, oldest first, each verbatim:
  write it to a temp file and run `gh pr comment <pr> --body-file <file>`. Prefix later rounds
  with `Review round <n>`. This makes the reviewer's work visible to the human.
- **Never merge by hand.** Normal-risk PRs are merged by the human; low-risk ones only via
  auto-merge in step 6d.

## 6b. CI gate
A PR is only done when CI is green, so wait for it: `gh pr checks <pr> --watch --interval 30`
(run it with a long timeout; it exits when all checks finish).
- **Green** → continue with step 6c.
- **Red** → read the failure (`gh run view <run-id> --log-failed`; the run id is in the check
  URL) and find the root cause. Treat it like a review finding: it counts as a fix round
  (same budget as step 5) and goes to the agent that owns the files. Ask that agent to
  reproduce the failure first (for DB-related failures: `scripts/pytest-fresh-db.sh`) and to
  prove the fix the same way. Commit `fix(<id>): <what CI caught>`, get a new review (every
  change after a review needs one), add a log line to the task file, push, post the review on
  the PR, update the PR body (what failed and why), and watch CI again.
- Red after the fix-round budget is used up, or a failure that isn't caused by this task
  (flaky test, infrastructure, secrets) → don't guess: block the task if it's the task's
  fault, otherwise report it and ask the user.

## 6c. AI review comments
The `review` check (`.github/workflows/ai-review.yml`) is advisory: it passes even when it
finds problems, so a green check says nothing about its findings. Once CI is green, read them:
- Summary: the PR comment starting with `## AI review (CI)`
  (`gh pr view <pr> --json comments`).
- Inline comments: `gh api repos/{owner}/{repo}/pulls/<pr>/comments` (author `claude[bot]`).

Verify each finding against the code yourself; the AI reviewer can be wrong. The severity is
the one in its `**[severity]**` label: words like "optional" in the text don't turn a minor
finding into a nit. Then:
- **Valid blocker, major or in-scope minor** → handle it like a reviewer finding in step 5
  (owner agent fixes it with a test, re-run checks incl. `scripts/pytest-fresh-db.sh` for
  backend changes, commit `fix(<id>): address AI review`, new reviewer round, push, post the
  review, update the PR body). It counts as a fix round. If the budget is used up, don't
  decide alone: ask the user whether to fix it now or list it as a follow-up.
- **Nits and out-of-scope findings** → add them to the PR body's follow-ups; out-of-scope
  minor ones also go into the task file's `## Follow-ups` (see step 6; commit
  `chore(<id>): record follow-ups` and push).
- **Findings you consider wrong** → reply to the comment with the reason
  (`gh api repos/{owner}/{repo}/pulls/<pr>/comments/<id>/replies -f body=...`); never drop
  one silently.

Every AI review leaves a trace in the task file, even with zero findings: add one log line
`- <date> orchestrator: AI review: <n> finding(s): #1 minor fixed | #2 nit follow-up | #3
minor invalid (replied)` (or `AI review: 0 findings`), commit `chore(<id>): log AI review`
and push. Each finding gets exactly one outcome: fixed, follow-up (PR body, plus
`## Follow-ups` for minor ones) or invalid (replied).

The AI review runs once per PR, not on every push. After fixes, watch CI again (step 6b);
for another AI pass, ask the user (it's the `ai-review` label, which costs usage).

## 6d. Auto-merge (only `risk: low`)
Arm auto-merge only if **all** hold; otherwise leave the PR for the human and say why in the
report:
- the task file **on `main`** has `risk: low` and `status: ready`
  (`git show origin/main:tasks/<file>`);
- the last reviewer report has `Verdict: APPROVE` and `Risk: low, confirmed`;
- CI was green, and every AI review finding has its outcome (step 6c), none still open;
- nothing in this run is waiting for a human decision.

Then, as the very last action on the branch:
1. Add `; auto-merge requested (risk: low)` to the AI review log line before committing it in
   step 6c, so no further commit is needed once arming works.
2. Take the sha of the commit you pushed last (`git rev-parse HEAD` on the task branch, not
   the GitHub API, which can lag behind a push), then
   run `gh pr merge <pr> --auto --squash --match-head-commit <sha>` with the full sha, as a
   command of its own (nothing else: the git-safety hook only allows this form and checks
   PR, head, risk and status on `main`, and the changed files; GitHub refuses to arm if the
   head moved). GitHub merges once the required checks on that commit pass. If the hook says
   the head doesn't match, GitHub hasn't seen the push yet: wait a few seconds and retry.
3. After arming, don't push to the branch: the hook blocks pushes to a task branch whose PR
   has auto-merge armed. If a change is needed after all, first
   `gh pr merge <pr> --disable-auto`, then follow the normal steps; arm again only if the
   conditions above still hold.

If the hook blocks the arming, don't look for a workaround: add a log line
`- <date> orchestrator: auto-merge refused: <hook reason>`, commit `chore(<id>): log merge
state`, push (allowed: nothing is armed) and report the reason; the PR waits for the human.
Arming needs a permission prompt unless the session runs in auto mode.

## 7. Report
Give the user: task id/title, PR link, CI result (green, or what failed), the AI review's
findings and what happened to each (fixed / follow-up / replied as invalid), test counts
(passed/failed/skipped), review rounds, merge state (auto-merge armed, or waiting for
the human and why), the final review's findings in one line each, and
anything that needs a human decision.
If this was the last open task of its feature, suggest `/retro F-<NNN>` once it is merged.
Then switch back to `main`.

## Blocking
On the task branch: set `status: blocked`, add a log line with the reason, commit
`chore(<id>): blocked`, and push the branch. `/board` reads the status from the branch, so the
block is visible without touching `main`.

## Rules
- Subagents can't see this conversation: always pass file paths and the relevant context.
- **You only edit task files** (`tasks/*.md`: status, checkboxes, log). You never
  edit code, tests, configs or docs, not even a one-character fix. Delegate it, however small.
- If the user asks for an unrelated change mid-task (e.g. a convention change), don't put it
  on the task branch. Finish or pause the task, then handle it separately (or via `/feature`).
- Git: only `switch`, `add`, `commit`, `fetch`, `pull --ff-only` and pushing `task/*` branches.
  Never `reset`, `merge`, `rebase`, `stash` or push `main`. If git is in an unexpected
  state, stop and ask the user.
- One task per invocation.
