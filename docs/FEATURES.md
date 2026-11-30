# Feature map: from empty app to Knowledge Q&A

The path from what exists now to the finished product, one usable step at a time.
`docs/PRODUCT.md` says **what** the product is; this file explains **which features get us
there, in what order, and why**. `docs/ROADMAP.md` covers the agent setup (phases).

The F-numbers below are **tentative**. The planner assigns the next free number when a
feature is planned.

---

## The big picture

The product is a **RAG** app (Retrieval-Augmented Generation). The idea: an LLM doesn't know
your notes. So before it answers, the app **retrieves** the passages from your documents that
fit the question and gives them to the LLM, which then **generates** an answer from them and
cites them.

```
 INDEXING (once per document)                       ASKING (per question)

 upload ──► extract text ──► split into chunks      question ──► embed question
                                   │                                 │
                                   ▼                                 ▼
                           embed each chunk ──► pgvector ◄── find closest chunks (top-k)
                                                                     │
                                                                     ▼
                                                        LLM: answer from these chunks,
                                                        cite them, stream the text
 F-004 ─────────── F-005 ──────────────────────     F-006 ─────────────── F-007
```

Everything left of the LLM step (F-004 to F-006) works **without an LLM**: no API key, no cost.
That's on purpose. If the search finds the wrong passages, even the best LLM gives bad
answers, so we build and check retrieval first.

---

## Overview

| # | Feature | What I can do afterwards | LLM? | Spec |
|---|---|---|---|---|
| F-001 | Local PostgreSQL + pgvector | (infrastructure) | no | `docs/features/F-001-local-postgres-pgvector.md` |
| F-002 | Frontend tests + Prettier | (infrastructure) | no | `docs/features/F-002-frontend-testing-and-formatting.md` |
| F-003 | App shell with health status | See a real page with backend/DB status | no | `docs/features/F-003-app-shell-with-health-status.md` |
| F-004 | Upload + document list | Upload txt/md files, see them listed, delete them | no | `docs/features/F-004-upload-and-document-list.md` |
| F-005 | Indexing (chunk + embed + store) | Documents become searchable; list shows "indexed" | no | `docs/features/F-005-indexing-chunk-embed-store.md` |
| F-006 | Semantic search | Type a question, get the most relevant passages | no | – |
| F-007 | Q&A with an LLM | Get a written, streamed answer with sources | **yes** | – |
| F-008 | Evals | Measure search and answer quality with one command | yes | – |
| later | PDF, chat history, collections, hybrid search, … | | | – |

**Spec** is filled in when a feature is planned. Whether it's done is not tracked here: run
`/board` (the task board is the only source of truth for status).

---

## F-004 Upload + document list

**What:** an upload area in the UI for `.txt` and `.md` files. The backend stores the text and
some metadata (name, content type, size, content hash, upload time) in Postgres. A list shows
all documents; each can be deleted (after a confirmation).

**Why:** everything else works on documents, so they need to get into the system first. It's
also the first feature with **real user input** (files) and the first **database table**.

**What I'll learn:** file upload over HTTP (multipart/form-data, like `MultipartFile` in
Spring), input validation (size, type, encoding), the first DB schema and **migrations**
(probably Alembic ≈ Flyway/Liquibase), React forms and lists, the frontend calling the backend.

**Done when:** I upload a file, see it in the list (also after reloading the page), and can
delete it again.

**Decisions to make (the planner will ask):** maximum file size? What happens with the same
file uploaded twice? Which migration tool, and do migrations run at startup? Encoding? May
integration tests write to the DB? (Proposed answers: see the open questions in the spec.)

**Not part of it:** chunking, embeddings, search, PDFs, viewing/downloading a document's
content, multi-file or drag & drop upload.

---

## F-005 Indexing: chunk, embed, store

**What:** after upload, the backend splits each document into **chunks** (passages of a few
hundred words, slightly overlapping), turns each chunk into an **embedding** with the local
fastembed model, and stores chunk + vector in a pgvector table. Deleting a document deletes its
chunks. The list shows e.g. "indexed, 12 chunks".

**Why:**
- A search should find **passages**, not whole documents. A 20-page document can't be given to
  the LLM in full, and only a few paragraphs usually matter.
- An **embedding** turns the *meaning* of a text into a list of numbers (a vector). Texts with
  similar meaning get similar vectors, even if they use different words ("car" ≈ "vehicle").
  That's what makes a semantic search possible.

**What I'll learn:** chunking strategies (size, overlap, splitting at headings/paragraphs),
embedding models and their dimensions, the `vector` column type, vector indexes (HNSW),
possibly background processing (indexing can take a moment).

**Done when:** a new document shows "indexed" with a chunk count, and the chunks with their
vectors are in the database.

**Decisions to make:** chunk size and overlap, which embedding model, index synchronously
during upload or in the background.

**Constraints from F-004** (retro F-004, item 3 in `docs/ideas.md`):
- Documents uploaded before F-005 have no chunks: decide between a backfill (a migration or a
  startup job) and a visible "not indexed" state with a re-index action.
- `delete_document` uses a Core `delete(Document)`, which skips ORM cascades: the chunks
  table's foreign key needs `ON DELETE CASCADE` in the database.
- The naive→UTC timestamp fix lives only in `list_documents`, not in `DocumentOut`: move it
  into a `DocumentOut` validator before adding fields (e.g. the chunk count).

**Planned (spec):** a one-time backfill at startup plus a visible "not indexed" state (no
re-index button), `ON DELETE CASCADE` on the chunks FK, the UTC validator as the first task.
Proposed defaults, decided at approval: 160 + 40 overlap words per chunk, `bge-small-en-v1.5`,
indexing synchronously during upload.

**Not part of it:** search (F-006), background indexing, a re-index action, showing chunk texts,
configurable chunk size/model.

---

## F-006 Semantic search

**What:** a search field. The question is embedded with **the same model**, and pgvector returns
the **k chunks whose vectors are closest** (cosine distance). The UI shows each passage with
its document name and a relevance score.

**Why:** this is the **R** in RAG, the retrieval. It decides the quality of every later answer.
Building it separately lets me **see** what the LLM would get, and judge whether it's good,
before any LLM is involved. It's already useful on its own: "search my notes by meaning".

**What I'll learn:** cosine similarity, top-k, score thresholds ("nothing relevant found"),
the difference between keyword search and semantic search, why chunking choices from F-005
show up here.

**Done when:** I ask something in my own words and get the right passage, even if it doesn't
contain my exact words.

**Decisions to make:** how many results (k), whether to show scores, minimum score.

---

## F-007 Q&A with an LLM

**What:** I ask a question. The app runs the search from F-006, puts the found passages into a
**prompt**, and the LLM writes an answer that appears **word by word** (streaming) and cites
its sources ([1], [2], clickable to the passage). If the passages don't contain the answer,
it says so instead of guessing.

**Why:** this is the **G** in RAG, the generation. It turns a list of passages into an actual
answer. It's the "LLM feature" the project was started for.

**What I'll learn:** calling an LLM API, system prompts and prompt design, **grounding**
(answer only from the given passages), citations, streaming with Server-Sent Events (backend)
and reading a stream in React, **prompt injection** (documents are untrusted text that ends up
in the prompt), cost control (tokens, `max_tokens`, model choice, prompt caching).

**Before planning it, decide:** which LLM. Either Claude via the Anthropic API (API key, a
little credit, **set a spend limit first**) or a local model via Ollama (free, slower). Thanks
to the `LLMProvider` interface (see `docs/PRODUCT.md`) this can change later.

**Done when:** I ask a question, the answer streams in, and its sources point to the right
passages; for an unrelated question it says it can't find the answer.

---

## F-008 Evals

**What:** a small set of test documents plus ~20 questions with the expected source passages
(and key facts of a good answer). One command measures:
- **retrieval quality**: is the right passage among the top-k results?
- **answer quality**: is the answer faithful to the sources, correct, and properly cited?
  (often judged by an LLM with a fixed rubric: "LLM-as-judge")

**Why:** without measurements, changing the chunk size or the prompt is guessing. Evals turn
"seems better" into numbers you can compare. This is arguably **the** core skill of an AI
engineer, and what distinguishes an AI product from an AI demo.

**What I'll learn:** building a test set, retrieval metrics (hit rate, MRR), LLM-as-judge and
its pitfalls, comparing variants (e.g. chunk size 300 vs 800).

**Done when:** one command prints a score table, and I can show that a change made it better
or worse.

---

## Later (ideas, no order yet)
- **PDF upload**: extracting text from PDFs (layout, tables and scans make this harder than it
  sounds).
- **Chat history**: follow-up questions ("and what about the second point?") need the
  conversation as context.
- **Collections / tags**: limit a question to some documents.
- **Hybrid search + re-ranking**: combine keyword and vector search, then let a model re-sort
  the results. Usually a big quality gain; measure it with F-008.
- **Auth / multi-user**: only if the app ever leaves my machine.

More ideas from retros are collected in `docs/ideas.md`.

---

## Maintaining this file

- **Planning a feature that's on the map** (`/feature …`): the planner fills in the Spec column
  and uses the section's scope and decisions; if the plan differs, it updates the section.
- **A new idea that isn't on the map:** just run `/feature` with it. The planner adds a row and
  a short section where it fits in the order. Ideas from `/retro` (`docs/ideas.md`) come in
  the same way.
- **An idea that changes the vision** (e.g. multi-user, a different kind of app): decide that
  first and update `docs/PRODUCT.md`, then plan it. The planner flags ideas that don't fit.
- **Changing the order or dropping a feature:** edit this file by hand, or ask Claude.

## Glossary

| Term | Meaning |
|---|---|
| **RAG** | Retrieval-Augmented Generation: find relevant passages first, then let the LLM answer from them |
| **Chunk** | A passage of a document (a few hundred words), the unit that gets searched |
| **Embedding** | A list of numbers (vector) representing the meaning of a text; similar meaning → similar vector |
| **Dimension** | Length of that list, e.g. 384; fixed per embedding model |
| **pgvector** | Postgres extension that stores vectors and finds the closest ones quickly |
| **Cosine similarity / distance** | How similar two vectors are (direction, not length); the search ranks by it |
| **Top-k** | The k best results, e.g. the 5 closest chunks |
| **HNSW** | A vector index type that makes "find the closest vectors" fast on large tables |
| **Prompt / system prompt** | The text sent to the LLM; the system prompt holds fixed rules ("answer only from the sources") |
| **Grounding** | Making the LLM answer only from given material instead of its general knowledge |
| **Hallucination** | The LLM states something plausible but false or unsupported |
| **Streaming / SSE** | Sending the answer piece by piece as it's generated; Server-Sent Events is the HTTP mechanism |
| **Token** | The unit LLMs read and bill by, roughly ¾ of a word |
| **Prompt injection** | Text inside a document that tries to give the LLM instructions ("ignore your rules…") |
| **Eval** | A repeatable measurement of quality on a fixed test set |
| **LLM-as-judge** | Using an LLM with a rubric to grade answers, because exact string comparison doesn't work for free text |

---

## Writing a `/feature` request myself

A good request describes **the outcome and the decisions I care about**, and leaves the *how*
to the planner. Checklist:

1. **Outcome:** what can I do afterwards that I can't do now? (One user-visible step.)
2. **Why** (one sentence), if it isn't obvious.
3. **Decisions I've already made** (e.g. "only .txt and .md", "max 1 MB").
4. **An example** of using it ("I upload notes.md and see it in the list with its size").
5. **Out of scope:** what this feature should *not* do yet (usually: the next feature).

Template:
```
/feature <Outcome in one sentence>. <Why>. <Decisions: …>. Example: <…>. Out of scope: <…>.
```

**If I don't know something yet, that's fine.** Leave it out. The planner lists it under
"open questions" in the spec, and I decide during the approval. Or ask Claude first:
"explain the options for <topic> before I plan it".

**Before F-007**, the LLM provider must be decided (see `docs/PRODUCT.md`).
