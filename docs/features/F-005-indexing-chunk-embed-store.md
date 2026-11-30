# F-005: Indexing – chunk, embed, store

## Goal
Make every document searchable (for F-006). When a document is uploaded, the backend splits its
text into slightly overlapping **chunks**, turns each chunk into an **embedding** with the local
`fastembed` model, and stores chunk text + vector in a pgvector table. Deleting a document
deletes its chunks. The document list shows whether a document is indexed and how many chunks it
has. Documents uploaded before F-005 get indexed by a one-time backfill at startup.

Source of truth for the scope: `docs/FEATURES.md` section "F-005", including the "Constraints
from F-004" (retro F-004, item 3 in `docs/ideas.md`). How each constraint is handled:

| Constraint | Handled by |
|---|---|
| Documents uploaded before F-005 have no chunks | Startup **backfill** (T-024) indexes every document with `indexed_at IS NULL`; the list shows "not indexed" for any document the backfill could not index. No re-index button (see open question 3) |
| `delete_document` uses Core `delete(Document)` (no ORM cascade) | `chunks.document_id` FK with **`ON DELETE CASCADE`** in the database (T-021); `delete_document` stays unchanged |
| naive→UTC fix only in `list_documents` | Moved into a `DocumentOut` validator **before** any field is added (T-018) |

## Backend contract (changes)

### New table `chunks`
| Column | Type | Meaning |
|---|---|---|
| `id` | integer, identity, PK | |
| `document_id` | integer, not null, FK → `documents.id` **ON DELETE CASCADE** | Owning document |
| `chunk_index` | integer, not null | 0-based position of the chunk in its document |
| `content` | text, not null | Chunk text (what F-006 shows and F-007 sends to the LLM) |
| `embedding` | `vector(384)`, not null | Passage embedding of `content` |

Constraints/indexes: unique (`document_id`, `chunk_index`); an index on `document_id`; an
**HNSW** index on `embedding` with `vector_cosine_ops` (F-006 ranks by cosine distance).

### Changed table `documents`
New column `indexed_at` (timestamptz, **nullable**): set when the document's chunks were stored;
`NULL` = not indexed. Existing rows get `NULL` from the migration (no data migration).

### `DocumentOut` (all endpoints that return documents)
Two new fields:
`{"id", "filename", "content_type", "size_bytes", "uploaded_at", "chunk_count": int,
"indexed_at": str | null}`. All timestamps are ISO 8601 **with a timezone** on every endpoint and
every driver (naive values are treated as UTC by a validator on `DocumentOut`).

### `POST /api/documents`
Unchanged validation and error table (F-004). New: after validation and the duplicate check, the
text is chunked and embedded, and the document, its chunks and `indexed_at` are stored in **one
transaction**. The `201` response has `chunk_count` = number of stored chunks and `indexed_at`
set.

| New situation | Status | Body |
|---|---|---|
| Embedding fails (model can't be loaded/downloaded, runtime error) | `500` | `{"detail": "Could not index the document"}`; **nothing** is stored, so a retry with the same file is not a `409` |

A whitespace-only file (allowed by F-004) yields `chunk_count: 0` with `indexed_at` set (indexed,
there is just nothing to search).

### `GET /api/documents`
Each item carries `chunk_count` (from the `chunks` table) and `indexed_at`. Order unchanged.
Still never loads `content` or embeddings.

### `DELETE /api/documents/{id}`
Unchanged contract; the database removes the document's chunks via the cascade.

### Startup backfill
In the lifespan, **after** `run_migrations`: index every document with `indexed_at IS NULL`, one
transaction per document, and log how many were indexed. DB unreachable → existing warning path.
Any other error (e.g. model download fails) → log a warning and **start anyway**; those
documents stay "not indexed" until the next start.

## Chunking rules (pure function, proposed defaults – open question 1)
- Line endings are normalized to `\n`.
- The text is split into **blocks**: separated by one or more blank (empty or whitespace-only)
  lines; additionally a Markdown heading line (`#` to `######` followed by a space) always starts
  a new block. Blocks are trimmed.
- **Words** = whitespace-separated tokens.
- Each chunk = up to **40 overlap words** (the last `min(40, n)` words of the previous chunk, `n`
  = its word count; none for the first chunk) followed by up to **160 new words**. So a chunk has
  at most 200 words.
- New words are packed from **whole consecutive blocks** while they fit into 160; a cut happens
  at a block boundary whenever possible. Only a block with more than 160 words is cut inside,
  into pieces of 160 words (the last piece may be shorter and may be packed with following
  blocks).
- Chunk text: the overlap words joined by single spaces, then the new part; inside the new part,
  whole blocks keep their original text and are joined by `\n\n`; pieces of a cut block are its
  words joined by single spaces.
- Whitespace-only text → no chunks. Same input → same output.

## Embeddings (proposed defaults – open question 2)
- Model: `BAAI/bge-small-en-v1.5` via `fastembed` (384 dimensions, ~67 MB ONNX, CPU). Chunks are
  embedded with `passage_embed` (F-006 will use `query_embed` for questions).
- Access through a small `Embedder` interface (`embed_passages(texts) -> list[list[float]]`,
  `dimension`), provided to the routes by a FastAPI dependency (`get_embedder`) so tests can
  override it. The real implementation loads the model lazily on first use and keeps it for the
  process lifetime. The model is downloaded once into fastembed's default cache directory.
- Unit tests and DB integration tests use a **fake embedder** (deterministic, 384 dims, no
  download). Only one test loads the real model (marked `integration`, checks the dimension and
  that "car" is closer to "vehicle" than to "banana"); E2E runs the real model.

## User-visible behavior
- Each row of the document list shows the index state after the upload time:
  - `indexed, 12 chunks` (`indexed_at` set, `chunk_count` ≠ 1, including `0 chunks`)
  - `indexed, 1 chunk`
  - `not indexed` (`indexed_at` is `null`)
- Uploading takes longer than before (embedding happens inside the request); the button keeps
  reading "Uploading…" until the response arrives. A new document appears already indexed.
- If indexing fails, the upload alert shows "Could not index the document" and the document is
  not added.
- After a backend restart, documents uploaded before F-005 show as indexed.

## Out of scope
- Search, query embedding, scores (F-006); anything with an LLM (F-007).
- Background/asynchronous indexing, an "indexing…" state, progress, polling.
- A re-index button or endpoint; re-indexing after changing chunk size or model.
- Showing chunk texts in the UI; fetching chunks via the API.
- Configurable chunk size / model via environment (constants in code are enough for now).
- Hardening from retro F-004 item 4 (double delete, per-row delete errors, load retry, stale
  upload error) and the shared frontend fetch helper (retro F-003 item 3).
- Changes to CI workflows (see open question 5).

## Technical approach
- **T-018** `DocumentOut` gets a validator that turns naive datetimes into UTC; the manual fix in
  `list_documents` is removed. Behavior on Postgres unchanged; on SQLite `POST` now also returns
  a timezone.
- **T-019** `backend/src/backend/chunking.py`: `split_into_chunks(text: str) -> list[str]`,
  constants for 160/40. Pure, no dependencies.
- **T-020** `backend/src/backend/embeddings.py`: `uv add fastembed`; `Embedder` protocol,
  `FastEmbedEmbedder` (lazy load), `get_embedder()` dependency (process-wide instance). A fake
  embedder for tests (e.g. a `conftest.py` fixture).
- **T-021** `uv add pgvector`; `Chunk` model (`pgvector.sqlalchemy.Vector(384)`), migration
  `0002` (chunks table, FK `ondelete="CASCADE"`, unique + `document_id` index, HNSW index
  `postgresql_using="hnsw"`, `postgresql_ops={"embedding": "vector_cosine_ops"}`, and
  `documents.indexed_at`). The `vector` extension already exists before migrations run
  (`ensure_vector_extension`).
- **T-022** an indexing function, e.g. `index_document(session, document, embedder) -> int`
  (chunk, embed, replace the document's chunks, set `indexed_at`), shared by upload and backfill;
  `upload_document` uses it before `commit`.
- **T-023** `list_documents` selects metadata + `count(chunks.id)` with an outer join/group by
  (or a correlated subquery).
- **T-024** `index_pending_documents(engine, embedder) -> int` called in the lifespan; existing
  unit tests that enter the lifespan must stub it like `run_migrations`.
- **T-025** frontend: `Document` gets `chunkCount: number` and `indexedAt: string | null`;
  `toDocument` validates them; `DocumentList` renders the status text.
- **T-026** Playwright: the upload flow asserts the status text (real model).

## Risks
- **First upload / first E2E run downloads the model** (~67 MB from Hugging Face). In CI this
  happens on every run of the e2e job and the backend job (no cache), costing time and depending
  on network. The E2E assertion on the status text needs a generous timeout (e.g. 60 s).
- **Upload latency**: a 1 MiB text is ~1 000+ chunks; CPU embedding may take tens of seconds in
  a single request. Acceptable for a local single-user app; if it isn't, background indexing is
  the follow-up (open question 4).
- **Token limit**: `bge-small-en-v1.5` reads at most 512 tokens and silently truncates. 200 words
  is ~260–300 tokens for prose, but code or long URLs tokenize worse.
- **Python 3.13 / Windows wheels**: `fastembed` pulls `onnxruntime` and `numpy`; verify
  `uv add fastembed` resolves on Python 3.13 (Windows locally, Linux in CI).
- **SQLite in unit tests**: `Vector` is stored as text there (fine for round-trips), the HNSW
  index degrades to a plain index, and SQLite ignores foreign keys unless
  `PRAGMA foreign_keys=ON`. The cascade must therefore be proven by a Postgres integration test.
- **Lifespan side effects**: the backfill runs on every start. Unit tests entering
  `TestClient(app)` as a context manager must stub it; two backend processes on the same DB
  (dev server + E2E) could backfill the same document concurrently: the unique
  (`document_id`, `chunk_index`) constraint makes one fail, which is logged and harmless.
- **Embeddings must stay comparable**: changing the model or the chunk rules later requires a
  re-index of all documents (out of scope now; F-008 will want this).
- **Interleavings in the UI**: no new UI action is added, but the longer upload makes existing
  races more likely (upload finishing before the first list load, a delete finishing during an
  upload). T-025 pins them with tests.

## Open questions (proposed defaults; the human decides at approval)
1. **Chunk size and overlap.** Proposed: **160 new + 40 overlap words (≤ 200 words)**, packed at
   paragraph/heading boundaries. Alternatives: larger chunks (e.g. 300–400 words; fewer, more
   context per hit, closer to the 512-token limit) or fixed character windows. F-008 will measure
   this.
2. **Embedding model.** Proposed: **`BAAI/bge-small-en-v1.5`** (fastembed's default, English,
   384 dims, small). If notes are partly German or other languages:
   `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (also 384 dims, ~220 MB). The
   schema is the same either way.
3. **Existing documents.** Proposed: **one-time backfill at startup** (idempotent, failure =
   warning) plus a visible "not indexed" state; **no** re-index action. Alternative: a
   "not indexed" state with a per-document "Index" button (new endpoint + UI + more async
   interleavings). A migration-based backfill is not proposed: it would make migrations depend
   on the ML model.
4. **Synchronous or background indexing.** Proposed: **synchronous inside `POST`** (atomic: no
   half-indexed documents, no polling, no "indexing…" state). Alternative: store first, index in
   a background task, show "indexing…" and poll.
5. **Model download in CI.** Tasks don't change `.github/workflows/` (pipeline changes are done
   in a session, see `docs/ROADMAP.md`). Proposed: **accept the download per CI run for now**;
   optionally the human adds an `actions/cache` step for fastembed's cache directory later.
6. **Indexing failure on upload.** Proposed: **`500` "Could not index the document", nothing
   stored.** Alternative: store the document as "not indexed" (needs the re-index action from
   question 3 to recover).

Approved decisions are recorded in `docs/PRODUCT.md` (task T-022).
