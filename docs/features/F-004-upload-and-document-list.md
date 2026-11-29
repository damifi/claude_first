# F-004: Upload `.txt` / `.md` files and manage the document list

## Goal
Get the user's own documents into the system: upload a `.txt` or `.md` file in the UI, store
its text plus a few metadata fields in Postgres, show all stored documents in a list, and delete
any of them. This is the first feature with real user input (files) and the first database
table, so it also introduces schema migrations (Alembic).

## Backend contract (new)
All routes under `/api/documents`. Error bodies use FastAPI's default shape
`{"detail": "<human-readable message>"}`.

### Stored per document (table `documents`)
| Column | Type | Meaning |
|---|---|---|
| `id` | integer, identity, PK | Document id used in URLs |
| `filename` | text, not null | Original file name (basename only, max 255 chars) |
| `content_type` | text, not null | Derived from the extension: `text/plain` (`.txt`) or `text/markdown` (`.md`) |
| `size_bytes` | integer, not null | Size of the uploaded file in bytes (as received) |
| `content_sha256` | text (64 hex chars), not null, **unique** | Hash of the uploaded bytes; used for duplicate detection |
| `content` | text, not null | Decoded UTF-8 text (a leading BOM removed) |
| `uploaded_at` | timestamptz, not null, default now | Upload time (UTC) |

### `POST /api/documents`
`multipart/form-data` with one file in the field `file`.

| Situation | Status | Body |
|---|---|---|
| Valid file | `201` | `DocumentOut` (below) |
| Missing `file` field | `422` | FastAPI validation error |
| Extension is not `.txt` / `.md` (case-insensitive) | `415` | `{"detail": "Only .txt and .md files are supported"}` |
| File larger than 1 MiB (1 048 576 bytes) | `413` | `{"detail": "File is larger than 1 MB"}` |
| File is empty (0 bytes) | `422` | `{"detail": "File is empty"}` |
| Not valid UTF-8, or contains a NUL byte | `422` | `{"detail": "File is not valid UTF-8 text"}` |
| File name longer than 255 characters | `422` | `{"detail": "File name is too long"}` |
| File name (after path stripping) contains a control character (Unicode category Cc, e.g. NUL, tab, newline, DEL) | `422` | `{"detail": "File name contains invalid characters"}` |
| A document with identical bytes already exists | `409` | `{"detail": "This file has already been uploaded as '<existing filename>'"}` |

`DocumentOut` (JSON): `{"id": int, "filename": str, "content_type": str, "size_bytes": int,
"uploaded_at": str (ISO 8601 with timezone)}`. The content and the hash are **not** returned.

### `GET /api/documents`
`200` with a JSON array of `DocumentOut`, newest `uploaded_at` first (ties: higher `id` first).
Empty array when there are no documents.

### `DELETE /api/documents/{id}`
`204` (no body) when deleted; `404 {"detail": "Document not found"}` when no such id.

## User-visible behavior
- The main area shows a section **"Documents"** (`<h2>`) with an upload form above the list.
- **Upload form**: a file input labelled "Choose a file" that accepts `.txt,.md`, and a button
  **"Upload"** (disabled while no file is chosen and while an upload is in progress; it reads
  "Uploading…" meanwhile). One file at a time.
  - On success the new document appears at the top of the list and the file input is cleared.
  - On failure an error message (`role="alert"`) shows the backend's `detail` text, e.g.
    "Only .txt and .md files are supported". If there is no usable `detail` (network error,
    5xx from the proxy), it shows "Upload failed. Please try again."
- **Document list**: one row per document with file name, size (human readable:
  `< 1024` bytes → `"<n> B"`, otherwise KB with one decimal, e.g. `"1.5 KB"`; up to 1 MB so MB
  isn't needed) and upload time (browser locale date+time), and a button **"Delete"** whose
  accessible name includes the file name ("Delete notes.md").
  - While loading: "Loading documents…". No documents: "No documents yet."
    Load failure: an alert "Could not load documents."
  - Clicking "Delete" asks for confirmation (`window.confirm("Delete notes.md?")`). On confirm
    the document is deleted and its row disappears; on cancel nothing happens. A failed delete
    shows an alert "Could not delete notes.md." and the row stays. A `404` on delete is treated
    as success (it's already gone) and the row is removed.
- After a page reload the list shows the same documents (they live in Postgres).

## Out of scope
- Chunking, embeddings, indexing status, search (F-005, F-006).
- PDF or any other file type; multi-file upload; drag & drop; upload progress bar.
- Viewing or downloading a document's content, renaming, editing.
- Pagination, sorting/filtering controls, bulk delete, undo.
- Client-side validation of size/type beyond the input's `accept` attribute (the backend decides).
- Moving `CREATE EXTENSION vector` into a migration (stays in `ensure_vector_extension`).
- Special handling of "database down" in the document endpoints (they may answer 500; the UI
  shows its generic error).
- Auth, multi-user.

## Technical approach
- **T-011 schema + migrations** (backend): `uv add alembic`. Alembic environment inside the
  package (e.g. `backend/src/backend/migrations/` with `env.py`, `script.py.mako`, `versions/`)
  so it can be run from code; `alembic.ini` in `backend/` for the CLI
  (`uv run alembic upgrade head`, `uv run alembic revision --autogenerate`). `env.py` takes the
  URL from `get_settings().database_url`, never from `alembic.ini`. A declarative `Base` and a
  `Document` model (e.g. `backend/src/backend/models.py`), and the first revision creating
  `documents`. A function `run_migrations(engine)` (upgrade to head) is called in the lifespan
  **after** `ensure_vector_extension`, with the same "DB unreachable → warning, start anyway"
  handling. This way the dev server, Playwright and CI get the schema without extra steps.
- **T-012 upload endpoint** (backend): router `backend/src/backend/documents.py`
  (`APIRouter(prefix="/api/documents")`), included in `main.py`. Validation in a pure function
  (bytes + filename → decoded text / error) so it is unit-testable without HTTP. Read at most
  `MAX + 1` bytes from the `UploadFile` to detect oversize files without reading arbitrarily
  large uploads. Duplicate check by `content_sha256` (look up first for the 409 message; the
  unique constraint is the safety net). Session via the existing `get_session` dependency.
  `python-multipart` already comes with `fastapi[standard]`.
- **T-013 list + delete endpoints** (backend), same router.
- **Backend tests**: unit tests use SQLite in-memory (`StaticPool`, `Base.metadata.create_all`)
  and override `get_session` via `app.dependency_overrides`; they must not run the lifespan's
  migrations against the real DB (monkeypatch `run_migrations` / `ensure_vector_extension`, or
  use `TestClient(app)` without the context manager). Integration tests hit the Compose DB and
  remove the rows they create (see open question 1).
- **T-014 API client** (frontend): `frontend/src/api/documents.ts` with `listDocuments`,
  `uploadDocument(file)`, `deleteDocument(id)`, a `Document` type, and a typed error carrying
  the backend `detail` when present. `FormData` for uploads (no manual `Content-Type` header).
- **T-015 list** and **T-016 upload form** (frontend): `DocumentList` and `UploadForm`
  components under `frontend/src/components/`, composed in a `Documents` section rendered in
  `<main>` of `App.tsx`. The section owns the documents state so a successful upload can
  prepend the returned document without refetching.
- **T-017 E2E** (Playwright): upload → listed → reload → still listed → delete → gone, using a
  unique file content per test (duplicate detection, parallel workers), plus one error flow.
  Files are created in memory via `setInputFiles({ name, mimeType, buffer })`.
- No new frontend dependencies.

## Risks
- **Lifespan now touches the schema**: existing unit tests entering `TestClient(app)` as a
  context manager (e.g. `test_vector_extension.py`, which patches `get_engine` to `object()`)
  will call `run_migrations` too and must be updated to patch it. A broken migration stops
  startup (only `OperationalError` is tolerated), like the vector extension today.
- **Integration tests now write to the DB**, which contradicts the current rule in
  `docs/PRODUCT.md` (see open question 1). Tests must clean up so reruns and E2E stay
  independent; the unique hash makes leftover rows visible as 409s.
- **Postgres `text` cannot store NUL (`\x00`)**: valid UTF-8 can contain it, hence the explicit
  rejection.
- **SQLite vs Postgres differences** in unit tests (timezone handling of `uploaded_at`, identity
  columns): assertions on exact timestamps belong in integration tests.
- **Concurrent duplicate uploads** race past the lookup; the unique constraint then raises
  `IntegrityError`, which must also map to `409`.
- **E2E data leaks into the dev DB** when run locally against the Compose DB; tests delete what
  they create, but a failed run can leave rows behind.
- `window.confirm` blocks the page: Vitest must stub it, Playwright must accept the dialog
  (`page.once('dialog', d => d.accept())`).

## Decisions (approved by human 2026-11-29: all proposed defaults in bold)
1. **Integration tests that write data.** `docs/PRODUCT.md` says integration tests are
   read-only. Proposed: **allow integration tests (and the migration in the lifespan) to change
   the schema via Alembic and to write rows, provided each test deletes what it creates**;
   record this in `docs/PRODUCT.md`. Alternative: a separate test database.
2. **Migration tool and when migrations run.** Proposed: **Alembic, run automatically at
   backend startup** (local single-user app; no extra CI/E2E steps). Alternative: only via
   `uv run alembic upgrade head`, which then needs steps in CI and the Playwright setup.
   Either way, record it in `docs/PRODUCT.md`.
3. **Maximum file size.** Proposed: **1 MiB** (plenty for notes; 413 above).
4. **Same file uploaded twice.** Proposed: **reject identical bytes with 409** (avoids duplicate
   passages in later search results). Alternatives: allow duplicates; or reject by same
   file name; or replace the existing document.
5. **Encoding.** Proposed: **UTF-8 only** (BOM stripped), everything else 422. Alternative: try a
   fallback (e.g. cp1252/Latin-1) for older Windows files.
6. **Metadata fields.** Proposed: **filename, content type, size, SHA-256, upload time**. Not
   planned: word/line count, title extracted from Markdown, last-modified time of the file.
7. **Delete confirmation.** Proposed: **`window.confirm`** (simple, testable). Alternatives: no
   confirmation; an inline "Are you sure?" with confirm/cancel buttons.
8. **Ids.** Proposed: **integer identity**. Alternative: UUIDs (not guessable, but irrelevant
   for a local single-user app).
