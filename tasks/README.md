# Task board

One Markdown file per task: `tasks/T-<NNN>-<short-slug>.md`. IDs are never reused.
Features are specified in `docs/features/F-<NNN>-<slug>.md`; tasks reference their feature.

## Status
Task files store only the **planning** statuses. Work in flight is derived from git/GitHub
(by `/board` and `/next-task`) and never written to `main`, so `main` needs no bookkeeping
commits.

Stored in the file:
- **backlog** – planned, not yet approved by the human
- **ready** – approved; can be picked when all `depends_on` tasks are `done`
- **blocked** – needs a human decision; the reason is the last log line
- **done** – set on the task branch in the PR's last commit, so it lands on `main` with the merge

Derived (not stored):
- **in progress** – a `task/<id>-<slug>` branch exists, no PR yet
- **in review** – an open PR from that branch

A task's branch is always `task/<id>-<slug>`, matching the file name `T-<NNN>-<slug>.md`.

## Template
```markdown
---
id: T-001
title: Short imperative title
feature: F-001
status: backlog
area: backend        # backend | frontend | fullstack | infra
risk: normal         # low | normal (see "Risk" below)
depends_on: []       # e.g. [T-000]
---

## Goal
One or two sentences: what and why.

## Acceptance criteria
- [ ] Concrete, testable statement (behavior, not implementation)
- [ ] ...

## Notes
Hints for the implementer: relevant files, constraints, out-of-scope items.

## Follow-ups
(Optional; added by the orchestrator when the PR is opened.) Unfixed minor review findings,
one line each: `- [minor] <file>: <problem> (review round <n> | AI review)`. Read by `/retro`.

## Log
- 2026-01-01 planner: created
```

## Risk
`risk: low` lets `/next-task` arm GitHub auto-merge (`gh pr merge <n> --auto --squash --match-head-commit <sha>`): the PR
merges by itself once the required checks pass. Everything else waits for the human. A missing
`risk` field counts as `normal`.

A task is `low` only if **all** of these hold (when in doubt: `normal`):
- it changes only application code and tests: `backend/src/backend/` (not `migrations/`),
  `backend/tests/`, `frontend/src/`, `frontend/e2e/`, plus its own task file;
- no API contract change (routes, status codes, request/response fields), no DB schema change,
  no new or updated dependency, no config, CI, hook, agent or skill change, no new decision in
  `docs/PRODUCT.md`;
- no `manual:` acceptance criteria.

The planner proposes the value; the human approves it with the plan. The git-safety hook reads
it from the task file **on `main`** and checks the PR's changed files, so an agent can't raise
a task's risk level by editing the file on its branch.

## Sizing rule
A task must be completable in one focused session: roughly ≤ 300 changed lines, one concern,
independently testable. If it isn't, split it.
