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

**Q6. What counts as a "duplicate" here, and what slips through?**
F-004 rejects an upload with `409` when the same content is already stored (decision 4 in
`docs/features/F-004-upload-and-document-list.md`, `upload_document` and `validate_upload` in
`backend/src/backend/documents.py`). Work out exactly what is compared. Then name at least two
ways the *same text, as far as a reader is concerned* can still end up stored twice, and what
that would do to search results once F-005/F-006 exist.

> **Background:** A RAG system (retrieval-augmented generation) answers a question in two
> steps: it *retrieves* the k passages ("chunks") most similar to the question, then hands
> them to an LLM as context. The first step of the pipeline is **ingestion**: getting
> documents in, cleaned and stored, so they can later be chunked and embedded. Ingestion
> quality limits everything downstream ("garbage in, garbage out"), and duplicate content is
> a classic problem: identical passages compete for the same k slots. Systems usually
> deduplicate *exactly* (a hash of the bytes or of normalized text) and sometimes *near*
> duplicates (e.g. MinHash, or embedding similarity).
> Pointers: `docs/FEATURES.md` (F-005, F-006), PR #18 (T-012). Java analogue: an
> idempotency key / unique business key on an import job.

*My answer:* There are checks for empty content, max length, invalid characters, media type (only md and txt files allowed) and only UTF-8 text is allowed. The content of the document itself is compared using the sha256 of the upload and comparing it with the sha256 of the stored document. If this differs the same document (e.g. with additional white spaces) or near identical content is let through the check and will be uploaded to the db. This would later cause issues as the identical or near identical text would compete for the same k slots.

*Review:* 🟡 The core is right: the SHA-256 of the upload is compared with the stored
`content_sha256` (a unique column, `models.py:18`). Text that differs only slightly gets
through, and the copies would compete for the same top-k slots. Three things are missing:
- **What exactly is hashed.** The hash is taken over the **raw uploaded bytes**, *before*
  decoding and before the BOM is stripped (`hashlib.sha256(data)` in `validate_upload`). The
  file name plays no part: the same bytes under another name are rejected.
- **Concrete ways through.** The question asked for two. A file with a BOM and the same file
  without one get different hashes, but end up with **byte-identical `content`** in the DB.
  CRLF vs LF line endings and trailing whitespace are the other classic cases. "Near
  identical content" is the right category, but it needs examples to show you know where
  the check is blind.
- **Effect beyond top-k.** The LLM gets the same passage twice, which wastes context tokens
  and adds no information. The cited sources list two "different" documents. Deleting one
  copy leaves the other one answering.
The first sentence (empty file, size limit, file type, UTF-8) describes input validation, not
duplicate detection, so it doesn't answer the question.

*Corrected:*

**Q7. Which stored field serves which later RAG step?**
Go through the columns of the `documents` table (`backend/src/backend/models.py`, the spec's
"Stored per document" table). For each one, say which later step uses it: chunking, embedding,
retrieval, showing the source of an answer, or re-indexing, or "none, it's for the UI". Then
read item 3 of "Retro F-004" in `docs/ideas.md`: what does F-005 still need from F-004's data
model, and why can't F-005 just ignore documents that already exist?

> **Background:** Indexing turns a document into chunks and each chunk into an **embedding**:
> a vector of a few hundred numbers that encodes the chunk's meaning, so similar meanings
> land close together. The index stores the chunk text, its vector and a link back to its
> source document. That link matters twice: for **citations** (an answer should say which
> document it came from, so a human can check it), and for **re-indexing** (when the
> chunking or the embedding model changes, or a document changes, its chunks must be rebuilt;
> vectors from different models can't be compared). Metadata stored at ingestion time decides
> what the later steps can do.
> Pointers: `docs/FEATURES.md` (F-005 to F-007), `docs/PRODUCT.md`. Background reading:
> <https://www.anthropic.com/news/contextual-retrieval> (first half: how a RAG index is
> built). Java analogue: a JPA entity whose fields later batch jobs depend on.

*My answer:* chunking: content, embedding: content (chunks), retrieval, showing the source of the answer: id, filename , re-indexing: id, filename (maybe not needed as id may be enough), none its for the UI: uploaded_at, size_bytes, content_type

Every Document uploaded before F-005 has no chunks, so a new chunks table would need ON DELETE CASCADE otherwise the delete would not delete chunks.

*Review:* 🟡 Several mappings are right: `content` → chunking, `filename` (via `id`) → showing the
source, `id` → linking chunks back to their document and rebuilding them. Corrections:
- **Embedding and retrieval use no `documents` column directly.** The chunk text is
  embedded, and retrieval searches the chunk vectors in a separate chunks table. The
  document fields only come back in when the hit is shown or cited.
- **`content_sha256` is missing.** It's the ingestion-time duplicate guard (Q6), and later
  the cheap way to tell that a document's text is unchanged, so re-indexing can skip it.
- **`content_type` isn't UI-only.** Markdown can be chunked along headings, plain text along
  paragraphs. That's one of F-005's chunking decisions (`docs/FEATURES.md`, F-005).
- `uploaded_at` can also appear in a citation ("notes from 24 Nov"), so it isn't pure UI.
- **Second part:** you joined two separate problems with "so". (1) Documents uploaded before
  F-005 have no chunks, so F-005 needs a **backfill** (index them afterwards) or a visible
  "not indexed" state. Otherwise they silently never show up in search. (2) Independently,
  `delete_document` uses a Core `delete(Document)` (`documents.py`), which skips
  ORM-level cascades. The chunks foreign key therefore needs `ON DELETE CASCADE` in the
  database. The third point from the retro (UTC normalization only in `list_documents`, not
  in `DocumentOut`) is missing.

*Corrected:*

**Q8. Why did one word in a prompt make a real bug disappear?**
On PR #23, the AI review in CI found a real bug (double-clicking "Delete" sends two requests)
and labelled it minor, but the finding ended up nowhere. Read the AI review's comments on
PR #23, the prompt in `.github/workflows/ai-review.yml` (the "Severities" line), step 6c of
`.claude/skills/next-task/SKILL.md`, and the fix in PR #26. Explain the chain from the prompt
wording to the lost finding. Why does the fix touch **both** the reviewer's prompt and the
orchestrator's instructions? And what would make this more robust than better wording?

> **Background:** Using an LLM to judge or review the output of another system (often another
> LLM) is called **LLM-as-a-judge**. Its output is only useful if the next step can act on
> it reliably, so judges are usually given a fixed rubric (e.g. severity levels with clear
> definitions) and a fixed output format. LLMs follow the *whole* prompt, including side
> remarks: a word in a definition can shift how the model phrases or labels its findings. In
> a multi-agent pipeline, each agent's output is the next agent's input, so a vague
> convention on either side can drop information silently. A common remedy is
> **structured output** (e.g. JSON with an enum field) that code, not another LLM, checks.
> Pointers: PR #20 (when step 6c was added), PR #26. Background reading:
> <https://www.anthropic.com/research/building-effective-agents>. Java analogue: an
> untyped `String status` passed between services versus an enum in a shared contract.

*My answer:* The AI reviewer judged the severity wrong. The word optional let the agent to downgrade a minor finding to a nit. It now always uses the severity label. A more robust way is to use structured output to make the check in code, not in another LLM.

*Review:* 🟡 Structured output checked by code is exactly the robust fix ✅. The chain is a bit
off, though. The AI reviewer **labelled the finding correctly as `**[minor]**`**, then ended
with "This is optional." (PR #23, finding 1). Its prompt defined `nit (optional)`, so the model
mixed the nit wording into a minor finding. The finding was lost on the **receiving** side:
the orchestrator (step 6c of `/next-task`) read the prose instead of the label, and nothing
forced it to record an outcome per finding. So the label wasn't wrong. Label and text
contradicted each other, and the consumer trusted the text.
Why both places (not answered): the prompt fix stops the producer from writing the
contradiction. The skill fix makes the consumer rely only on the label, and adds a mandatory
log line with one outcome per finding, so a drop becomes visible even if the wording slips
again. That's defense in depth between two LLM steps; neither side should depend on the
other's prose. "It now always uses the severity label" is true only for the orchestrator.

*Corrected:*

**Q9. Why did the agents miss the race, and why did the reviewer find it?**
T-016 (upload form) needed two fix rounds for races: an upload that finished before the
first list load, and an upload after a failed load that hid the error. Read the task file
`tasks/T-016-upload-form.md` (acceptance criteria and log), the review comments on PR #24, and
the agent files `.claude/agents/test-writer.md`, `implementer.md` and `reviewer.md`. Explain
why the test-writer and implementer didn't handle these cases while the reviewer did. What
does that tell you about *where* knowledge has to live in an agent pipeline? Then look at the
change to `planner.md` in PR #26: does it fix the cause, and what does it cost?

> **Background:** Subagents start with a fresh, empty context: they know only their own
> instructions (the agent file) and what the orchestrator passes them, usually a file path.
> In a TDD pipeline, the test-writer turns acceptance criteria into tests and the implementer
> writes the least code that makes them pass. Each agent tends to do what it is asked, well,
> and not much more. A reviewer has a different instruction: look for what's missing. Where
> a requirement is written down (spec, task, agent prompt, test) decides which agent can act
> on it, and how early. Late findings cost a full fix-and-review round.
> Pointers: `tasks/README.md`, `.claude/skills/next-task/SKILL.md` steps 3–5, Q3 in this file.
> Background reading: <https://www.anthropic.com/research/building-effective-agents>
> (orchestrator-workers, evaluator-optimizer). Java/Angular analogue: a ticket's acceptance
> criteria versus what QA tests in review.

*My answer:* /

*Review:* ❌ Not answered (`/`). Pointers for your *Corrected*:
- Compare what each agent is **told to do**. The test-writer turns the task's acceptance
  criteria into tests (`test-writer.md`, Process 3–4). The implementer writes code until
  those tests pass. Neither is asked to look for problems that no criterion mentions.
  `reviewer.md` is.
- Now read T-016's criteria: does any of them mention an upload during the initial load, or
  after a failed load? PR #24, round 1, finding 1, and the AI review minor are exactly those
  two cases.
- Then the "where must knowledge live" part: a requirement can only shape the work of the
  agents that see it, at the moment they see it. Think about which agent first sees the
  spec, and what one missing line there costs later (count the fix rounds in T-016's Log).
- For PR #26's `planner.md` rule, weigh what it fixes (the cause, upstream) against what it
  costs (more criteria and tests per UI task, and the risk of over-specifying).

*Corrected:*

**Q10. Hands-on: sneak a duplicate past the check.**
Start the stack (`docker compose up -d`, backend `uv run fastapi dev src/backend/main.py`,
frontend `npm run dev`) and upload `samples/valid/sourdough-notes.md`. Then, **outside the
repo** (e.g. in your Downloads folder), make copies of that file and change them so that a
person would call them "the same notes": try at least two kinds of change from your Q6 answer
(e.g. line endings, a BOM, one extra space at the end). Upload each copy. Look at: which
copies are rejected and which are accepted, and how the stored rows differ
(`docker compose exec db psql -U app -c "select id, filename, size_bytes, left(content_sha256, 12) from documents"`).
Then think ahead: if F-005 chunked all of these, what would a search for "how long should the
bulk fermentation take?" return in its top 3? Delete the copies in the UI afterwards.

> **Background:** A **hash** like SHA-256 maps any input to a fixed-size fingerprint; changing
> a single byte gives a completely different hash. That makes it perfect for detecting
> *identical* data and blind to *similar* data. Text that looks the same on screen can differ
> in bytes: Windows uses CRLF line endings and Unix uses LF, some editors add an invisible
> byte-order mark (BOM) at the start, and trailing whitespace is invisible. **Normalizing**
> text before hashing (e.g. unify line endings, strip whitespace) makes the check catch more,
> at the cost of deciding what "the same" means.
> Pointers: `validate_upload` in `backend/src/backend/documents.py`, `samples/README.md`.
> Java analogue: `MessageDigest.getInstance("SHA-256")` over a file's bytes versus over
> `String.strip()` of its text.

*My answer:* The search would return the same or almost the same texts/vectors in its top 3.

*Review:* 🟡 The prediction points the right way, but it's one line, and the hands-on part
(which copies were rejected or accepted, how the rows differ) isn't reported. Run it and add
what you observed under *Corrected*. Things to look for:
- Which kinds of change produced a new row, and whether `size_bytes` differs while the text
  looks the same.
- For a BOM copy, compare the stored `content` of both rows (`select id, md5(content) from
  documents`). What does that tell you about where the hash is taken?
- A sharper prediction: the top 3 for the bulk-fermentation question would be the *same*
  "Bulk ferment…" chunk from each copy, under different file names. That pushes out the
  *other* relevant chunk ("Too little bulk fermentation gives a dense crumb…"), so the LLM
  would get less information, not more. That's the real cost of duplicates in retrieval.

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
