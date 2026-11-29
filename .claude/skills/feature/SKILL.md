---
name: feature
description: Plan a new feature idea into a spec and task files using the planner subagent, then get human approval. Use when the user wants to add a new feature or idea to the project.
argument-hint: "<feature idea>"
disable-model-invocation: true
---

# /feature – plan a new feature

You are the **orchestrator** running in the main session. The feature idea is:

> $ARGUMENTS

If no idea was given, ask the user for one and stop.

## Steps
1. Delegate to the **planner** subagent. Pass it the idea verbatim plus any relevant context
   from this conversation. Ask it to create the feature spec and task files with `status: backlog`.
2. When it returns, read the created spec and tasks yourself and sanity-check them:
   numbering, `depends_on` graph, testable acceptance criteria, sizing. Fix small format
   problems directly; send bigger problems back to the planner.
3. Present to the user: a short summary of the spec, the task table, and the open questions.
4. **Approval gate:** ask the user to approve, adjust, or reject.
   - Approve → set every task of this feature to `status: ready` and add a log line
     `- <date> orchestrator: approved by human`.
   - Adjust → apply the feedback (directly for small edits, via the planner for larger ones),
     then ask again.
   - Reject → delete the created spec and task files, and revert the planner's changes to
     `docs/FEATURES.md` (`git checkout -- docs/FEATURES.md`).
5. Commit the spec, task files and `docs/FEATURES.md` on `main` with message `plan: F-<NNN> <title>`.
   Never push `main`; tell the user to push.

Only edit files in `docs/features/`, `tasks/` and `docs/FEATURES.md`. Git: only `status`, `add`, `commit`; never
`reset`, `merge`, `rebase` or `stash`. If git is in an unexpected state, stop and ask the user.

Never start implementing in this skill. Implementation happens via `/next-task`.
