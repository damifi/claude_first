---
name: board
description: Show the task board grouped by status, or sync task statuses with merged pull requests. Use when the user asks about the board, progress, or what's next.
argument-hint: "[sync]"
---

# /board – task board overview

Argument: $ARGUMENTS

## Show (default)
Read the frontmatter of every `tasks/T-*.md` file and print a compact table grouped by status
(`in_progress`, `review`, `ready`, `blocked`, `backlog`, `done`) with id, title, area,
depends_on and PR link. Below it, state which task `/next-task` would pick next and why,
and list blocked tasks with their reason (last log line).

## Sync (`/board sync`)
For each task with `status: review` and a `pr:` URL, check it with `gh pr view <url> --json state`.
If it is `MERGED`: switch to `main` and run `git pull --ff-only`, set the task to
`status: done`, add a log line, and commit `chore: mark <ids> done`. Report what changed.

Git safety:
- Only `switch`, `pull --ff-only`, `add` and `commit`. Never `reset`, `merge`, `rebase` or
  `stash`, and never push `main` (the user pushes).
- If the working tree isn't clean or the fast-forward fails (local `main` diverged from
  `origin/main`), **stop**: show `git status` and `git log --oneline main origin/main -5`
  and ask the user how to proceed.
- Only edit `tasks/*.md`.
