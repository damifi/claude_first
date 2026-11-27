---
name: board
description: Show the task board grouped by status, combining task files on main with live branch and pull-request state from GitHub. Read-only. Use when the user asks about the board, progress, or what's next.
---

# /board – task board overview (read-only)

Task files on `main` store only `backlog`, `ready`, `blocked` and `done`. A task becomes
`done` on `main` when its PR is merged (the PR itself contains the status change). Work in
flight is **derived** from git and GitHub, never written to `main`.

## Gather
- `git fetch --prune` (updates remote branches; does not touch your working tree)
- Task files: frontmatter of every `tasks/T-*.md` **as on `origin/main`**
  (`git show origin/main:tasks/<file>`), so the board is right even if you're on a branch.
- Open PRs: `gh pr list --state open --json number,title,headRefName,url`
- Task branches: `git branch -r --list 'origin/task/*'` plus local `git branch --list 'task/*'`

## Derive each task's status (first match wins)
1. File on `main` says `done` → **done**
2. Open PR from `task/<id>-*` → **in review** (show PR link)
3. A `task/<id>-*` branch exists → read the task file on that branch
   (`git show <branch>:tasks/<file>`): `blocked` → **blocked** (last log line = reason),
   otherwise **in progress**
4. Otherwise the status from the file on `main` (`ready`, `backlog`, `blocked`)

## Output
A compact table grouped as: in progress, in review, ready, blocked, backlog, done, with
id, title, area, depends_on and PR link. Below it: which task `/next-task` would pick next and
why, and the reason for each blocked task.

Notes worth flagging to the user:
- A branch whose PR was **closed without merging**: the task looks "in progress"; say so.
- Merged PR but the task file on `main` isn't `done` (older tasks or a missed step): point it
  out so the user can fix it.

## Rules
Never edit files, commit, switch branches, pull or push. This skill only reads.
