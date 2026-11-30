# Learnings

My personal learning log for this project. Written in my own words. Claude reviews the answers,
but never writes them for me.

**How to use**
- After each feature: write 3–5 bullets under the feature, from memory, before looking anything up.
- Self-check questions: answer them under *My answer*, then ask Claude to review. The review
  goes under *Review* and my answer stays as I wrote it. Rewrite it below the review once I
  understand the gap (*Corrected*).
- Score: ✅ correct and complete · 🟡 partly · ❌ missed the point

---

## Milestones

| Phase | Theme | Status | Key concepts |
|---|---|---|---|
| 1 | Foundation | ✅ | uv, Vite, `CLAUDE.md`, permissions, Docker/WSL |
| 2 | Agents + task board | ✅ | subagents, skills as orchestrator, TDD pipeline, approval gates, derived state |
| 3 | Harness | ✅ | hooks, CI, AI review in CI, branch protection, E2E |
| 4 | Autonomy | ⬜ | worktrees, auto-merge, `/loop`, Agent SDK |
| 5 | Reuse | ⬜ | plugins, marketplace, stack-agnostic agents |
| – | AI engineering (product) | ⬜ | chunking, embeddings, vector search, LLM API, streaming, evals |

---

## Phase 1 – Foundation ✅

### What I learned
- …

---

## Phase 2 – Agents + task board ✅

### What I learned
- …

### Features

#### F-001 Local PostgreSQL + pgvector
- …

#### F-002 Frontend tests + Prettier
- …

#### F-003 App shell + status indicator
- …

### Self-check

**Q1. Why isn't the orchestrator an agent file?**

*My answer:* The subagent cannot start other subagents so the orchestrator cannot be an agent. It
delegates its work to agents defined as .md files.

*Review:* ✅ Correct. To make it complete: the orchestrator is the **main session** running a
**skill** (`/next-task`). The skill file is just instructions loaded into that session. A useful
side effect: the main session keeps the overview while each subagent's heavy work (reading
code, running tests) stays in the subagent's own context and only a summary comes back.

---

**Q2. Why can't a deny rule reliably block `git reset --hard`, and what can?**

*My answer:* A deny rule did not block git reset --hard as it specified a specific branch. We had
to include wildscards to prevent it.

*Review:* 🟡 Partly. The branch wasn't the issue. The rule `git reset --hard *` matches the
**command text by prefix**. The orchestrator ran `git reset -q --hard origin/main`, and the
extra `-q` in front of `--hard` meant the prefix no longer matched. Broadening it to
`git reset *` helps, but it's still text matching: `git -C . reset --hard`, a command inside a
script or `bash -c "…"` would still get through.
*What can:* (1) a **PreToolUse hook** that parses the command properly instead of matching a
prefix (better, but still on the client), and (2) **server-side enforcement** like GitHub
branch protection, which no local command can bypass. Rule of thumb: deny rules catch
**mistakes**; enforcement has to live **outside the agent's reach**.

*Corrected:* The rule git reset --hard did not prevent the agent from executing git reset -q --hard origin/main as the -q infront of --hard prevented the prefix matching from matching the rule. For actual prevention we we need either PreToolUse hook that parses the command or even better server-side enforcement.

*Review (corrected):* ✅ The cause (`-q` breaks the prefix match) and both real fixes are right.
One nuance to keep: the hook is better because it *parses* instead of prefix-matching, but it
still runs on your machine; server-side wins because it is **outside the agent's reach**.

---

**Q3. Why does the test-writer write tests before the implementer, and why isn't that enough
on its own (PR #10)?**

*My answer:* The test writer writes failing tests that act as an checklist for the
implementation. The tests are failing at the beginning (no implementation exists) and once the
implementation is done the tests are run again to verify the code. This is not guaranteed to
proof the implementation is complete as the tests may already be green for other reasons, such
as an expected failure comes from a dependency/infrastructure instead of the implementation
itself.

*Review:* 🟡 Good on red → green; one key reason is missing, and the PR #10 point is close but
not exact.
- **Missing reason:** **independence**. If the implementer writes its own tests, it tests what
  it built, not what was asked. Tests written first from the acceptance criteria can't be
  shaped by the implementation.
- **PR #10, precisely:** the test passed **with or without** the code it was supposed to check.
  The mocked `fetch` ignored the abort signal, and React 19 silently ignores state updates
  after unmount, so nothing the test observed depended on the guard. The test was **not
  observing the behavior** at all.
- **The general lesson:** ask of every test, *"would this fail if I deleted the code?"* That's
  what the reviewer now checks (an unproven criterion = major). Tools can automate it too
  (**mutation testing**). Related: a red test must fail **for the right reason**, i.e. missing
  behavior, not a typo or a broken import.

*Corrected:* The test writer writes test before the implementer to be independent of the implementation. If the implementer also would write the tests it may write tests that test the implementation, instead of the actual expected behavior of the requirements. PR #10 passed with and without the implementation. 

*Review (corrected):* 🟡 Independence ✅ now. The second half of the question is still only
half answered: you state the PR #10 *symptom*, but not **why** or **what it teaches**.
- *Why:* the mocked `fetch` ignored the abort signal and React 19 silently drops state updates
  after unmount, so the test never observed the guard it was meant to check.
- *So:* writing tests first doesn't guarantee they **observe the behavior**. The check is
  "would this test fail if I deleted the code?" (now a reviewer rule; mutation testing
  automates it).

---

**Q4. What belongs in `CLAUDE.md`, and what doesn't?**

*My answer:* Rules that every agents needs such as project setup, infrastructure and project
specific rules and conventions. CLAUDE.md should not contain rules and requirements that only
specific agents need.

*Review:* ✅ Correct. Additions:
- **Keep it short:** it's loaded into the main session *and every subagent*, so each line costs
  tokens many times over.
- **Role-specific rules** go into the agent file. **Large details** go into separate docs that
  are linked by path (`docs/PRODUCT.md`, `docs/ROADMAP.md`) and read only when needed.
- **Leave out** what an agent can find in the code itself, anything that changes often, and
  secrets, of course.

---

**Q5. When do you use `/clear`, and when `/compact`?**

*My answer:* Clear should be used after a feature or task is complete, as each feature or task
is specified such that an orchestrator can work on it without any context. /compact should be
used for when context is required, i.e. if I have questions regarding a implementation or a
feature itself.

*Review:* 🟡 `/clear` ✅. `/compact` is slightly off: if you have questions about what just
happened, **just keep talking** (don't clear yet), because the full context is still there.
`/compact` is for when the context is **getting full but you still need to continue the same
work**, e.g. in the middle of a long task. It replaces the history with a summary, so details
are lost. Sequence: finish the task → discuss it → `/clear` → next task.

*Corrected:* use /compact when the context is getting really large (or full), but the task is not complete and needs to be continued. Use /clear when a task is complete (after potential questions are answered/discussed) and before starting the next task. 

*Review (corrected):* ✅ Correct. Worth remembering the cost: `/compact` replaces the history
with a summary, so details are lost. Finishing a task before the context fills up is better
than compacting in the middle of it.

---

## Phase 3 – Harness ✅

### What I learned
- …

### Features

#### F-004 Upload + document list
- …

**Q6. Migrations at startup: why here, and why not everywhere?**
The backend runs Alembic `upgrade head` in the FastAPI lifespan, right after
`ensure_vector_extension` (`backend/src/backend/main.py:17-28`,
`backend/src/backend/migrations/`; decision 2 in `docs/features/F-004-upload-and-document-list.md`).
How does this compare to Flyway/Liquibase in a Spring Boot app? What does it give this project,
and what problems would it cause for a production service running several instances at once?

*My answer:*

*Review:*

*Corrected:*

**Q7. What happens if two tabs upload the same file at the same moment?**
Walk through `upload_document` in `backend/src/backend/documents.py` for both requests. Which
one gets `201`, what does the other one get, and which lines decide that? Why does the code keep
**both** the `select` lookup and the unique constraint on `content_sha256`, when either one looks
enough on its own?

*My answer:*

*Review:*

*Corrected:*

**Q8. What can a SQLite unit test not tell you about Postgres?**
The backend unit tests use an in-memory SQLite engine with `StaticPool` and swap the DB session
via `app.dependency_overrides[get_session]` (`backend/tests/test_documents_list_delete.py:20-39`).
Why `StaticPool`, and what is the Spring equivalent of `dependency_overrides`? Then look at the
"naive values" comment in `list_documents` (`documents.py`, PR #21): what kind of bug can this
test setup hide, and which tests in this repo catch it instead?

*My answer:*

*Review:*

*Corrected:*

**Q9. Why does `Documents.tsx` pass a function to `setDocuments`?**
In `frontend/src/components/Documents.tsx`, `onUploaded` calls
`setDocuments((docs) => [doc, ...(docs ?? [])])` instead of `setDocuments([doc, ...documents])`,
and the initial load merges into `prev` instead of replacing it. Explain what could go wrong
with the simpler versions, using the race that T-016 needed fix rounds for (PR #24). How would
the same bug show up in an Angular component that keeps the list in a field?

*My answer:*

*Review:*

*Corrected:*

**Q10. Hands-on: take away the duplicate lookup.**
On a branch (not `main`), comment out the two lines in `upload_document` that look up `existing`
and raise `_duplicate(...)`. Start the stack (`docker compose up -d`, backend dev server,
`npm run dev`) and upload the same file twice in the UI. Look at: the status code and message the
UI shows, the backend log, how many rows `documents` has for that file, and which code path
produced the response. Then, without trying it: what would happen if you instead removed
`unique=True` from the `Document` model in `backend/src/backend/models.py` and restarted? Why?
Revert or drop the branch afterwards.

*My answer:*

*Review:*

*Corrected:*

### Self-check
(questions added when the phase is done)

---

## AI engineering (product side) ⬜
Chunking · embeddings · vector search · retrieval quality · LLM API · streaming · prompt
injection · cost control · evals

---

## Open questions
Things I want to understand better (ask Claude, or try by hand):
- …
