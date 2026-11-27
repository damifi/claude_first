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
- If a task id was given, use it. Otherwise choose the lowest-numbered task in `tasks/` with
  `status: ready` whose `depends_on` tasks are all `done`.
- If none qualifies, report the board state (what's blocked and why) and stop.
- Make sure the working tree is clean and you are on an up-to-date `main`
  (`git status`, `git switch main`, `git pull`). If it isn't clean, stop and tell the user.

## 2. Start
- Create branch `task/<id>-<slug>`.
- In the task file set `status: in_progress`, `branch: <branch>`, add a log line.

## 3. Red – tests first
Delegate to **test-writer** with the task file path. Verify from its report that the new tests
exist and fail for the right reason. If it reports missing test infrastructure, mark the task
`blocked` with the reason and stop.
Commit: `test(<id>): <summary>`.

## 4. Green – implement
Delegate to **implementer** with the task file path. Verify all checks are green by running
them yourself (see `CLAUDE.md`). Commit: `feat(<id>): <summary>` (or `fix`/`chore` as fitting).

## 5. Review loop (max 2 rounds of fixes)
Delegate to **reviewer** with the task file path and branch name.
- `VERDICT: APPROVE` → continue.
- `VERDICT: CHANGES_REQUESTED` → send the findings to **implementer**, re-run checks, commit
  `fix(<id>): address review`, and review again.
- Still not approved after 2 fix rounds → set the task `blocked`, log the open findings, stop
  and ask the user for guidance.

## 6. Pull request
- Tick the acceptance-criteria checkboxes, set `status: review`, add a log line, commit.
- Push the branch and open a PR with `gh pr create`: title `<id>: <title>`, body with goal,
  criteria checklist, summary of changes, the reviewer's verdict and any nits, and new
  dependencies. Record the PR URL in the task's `pr:` field (commit + push).
- **Never merge.** The human merges; afterwards the task is set to `done` (by `/board sync`
  or manually).

## 7. Report
Give the user: task id/title, PR link, test counts, review rounds, and anything that needs a
human decision. Then switch back to `main`.

## Rules
- Subagents can't see this conversation: always pass file paths and the relevant context.
- Don't do the subagents' work yourself, except trivial fixes like a typo or formatting.
- One task per invocation.
