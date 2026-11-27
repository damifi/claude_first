# Task board

One Markdown file per task: `tasks/T-<NNN>-<short-slug>.md`. IDs are never reused.
Features are specified in `docs/features/F-<NNN>-<slug>.md`; tasks reference their feature.

## Status flow
`backlog → ready → in_progress → review → done`   (any state → `blocked`, with a reason in the log)

- **backlog** – planned, not yet approved by the human
- **ready** – approved; can be picked when all `depends_on` tasks are `done`
- **in_progress** – an agent is working on it (only one at a time for now)
- **review** – implemented, checks green, PR open; waiting for the human to merge
- **done** – merged to `main`

## Template
```markdown
---
id: T-001
title: Short imperative title
feature: F-001
status: backlog
area: backend        # backend | frontend | fullstack | infra
depends_on: []       # e.g. [T-000]
branch: null         # set when work starts, e.g. task/T-001-short-slug
pr: null             # set when the PR is opened
---

## Goal
One or two sentences: what and why.

## Acceptance criteria
- [ ] Concrete, testable statement (behavior, not implementation)
- [ ] ...

## Notes
Hints for the implementer: relevant files, constraints, out-of-scope items.

## Log
- 2026-01-01 planner: created
```

## Sizing rule
A task must be completable in one focused session: roughly ≤ 300 changed lines, one concern,
independently testable. If it isn't, split it.
