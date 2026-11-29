---
name: retro
description: Run a retrospective on a finished feature with the retro subagent and collect improvement ideas in docs/ideas.md for human triage. Use when all tasks of a feature are done.
argument-hint: "<feature id, e.g. F-003>"
disable-model-invocation: true
---

# /retro – look back at a finished feature

Feature: $ARGUMENTS

1. Make sure you are on an up-to-date `main` (`git switch main`, `git pull --ff-only`). If the
   tree isn't clean or the fast-forward fails, stop and tell the user.
2. If no feature id was given, use the most recent feature whose tasks are all `done`.
   If the feature still has tasks that aren't `done`, tell the user and ask whether to run anyway.
3. Delegate to the **retro** subagent with the feature id.
4. Show the user its suggestions. Ask which ones to act on:
   - a product or code idea → the user can start it with `/feature`
   - a process idea → discuss it with the user and change the agent or skill file together
     (pipeline changes are made in a session, not via `/feature`)
   - not wanted → leave it in `docs/ideas.md` or remove it, as the user prefers
5. Commit `docs/ideas.md` on `main` with `docs: retro F-<NNN>`. Never push `main`; tell the
   user to push.
6. Remind the user they can run `/learn F-<NNN>` for self-check questions on this feature.

Only `docs/ideas.md` may change in this skill. Git: only `switch`, `pull --ff-only`, `add`,
`commit`.
