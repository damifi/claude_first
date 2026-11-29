# Product brief: Personal Knowledge Q&A

## Vision
A web app where I upload my own notes and documents and ask questions about them in natural
language. Answers are grounded in my documents and cite the passages they came from.

## Target user
Single user (me) running the app locally. No multi-tenant concerns for now.

## Core use cases (MVP)
1. Upload documents (Markdown, plain text, PDF).
2. See the list of uploaded documents and delete them.
3. Ask a question and get a streamed answer that **cites its sources** (document + passage).
4. If the documents don't contain the answer, say so instead of guessing.

## Later ideas (not MVP)
- Chat history / follow-up questions with conversation context
- Tags or collections to scope a question to a subset of documents
- Answer-quality evals (golden question set) run in CI
- Hybrid search (keyword + vector), re-ranking
- Auth / multi-user

## How it works (RAG pipeline)
upload → extract text → split into chunks → embed chunks → store vectors
question → embed → retrieve top-k chunks → prompt LLM with chunks → stream answer with citations

## Technical decisions
| Decision | Choice | Status |
|---|---|---|
| Backend | Python 3.13, FastAPI | decided |
| Frontend | React + TypeScript (Vite) | decided |
| LLM | **Postponed.** Accessed only through an `LLMProvider` interface; tests use a fake. See "LLM integration" below | open |
| Embeddings | Local model via `fastembed` (free, no API key) | decided |
| Vector store | PostgreSQL + `pgvector`, run locally via Docker Compose | decided |
| DB access | Sync SQLAlchemy 2.x + psycopg 3 (`postgresql+psycopg://`); engine created lazily, never connects on import | decided |
| pgvector setup | On startup the backend runs `CREATE EXTENSION IF NOT EXISTS vector`. DB unreachable: log a warning and start anyway. Other errors stop startup, e.g. `InsufficientPrivilege` (pgvector is not a trusted extension, so an admin must pre-create it for such users). Likely moves into the first Alembic migration | decided |
| Schema migrations | Alembic. Migrations run automatically at backend startup (`run_migrations`, after the pgvector step; DB unreachable: warn and start anyway), so dev, CI and E2E get the schema without extra steps | decided |
| Streaming | Server-Sent Events from FastAPI | proposed |

Proposed decisions may be revisited; record changes here with a short reason.

## Test strategy
- Unit tests run without a database (sqlite or fakes).
- Tests marked `integration` need the Compose Postgres DB; they are skipped with a visible
  reason when it is unreachable. Integration tests and the startup migration may change the schema (via Alembic) and write rows, provided each test deletes what it creates.
- Frontend component tests: Vitest + React Testing Library + jsdom (`npm test`).
- E2E: Playwright (`npm run e2e`, Chromium only) against the real stack for user flows;
  error states via `page.route` interception. Few tests, one per user-visible flow.
- Coverage is measured in CI (`pytest-cov` with branch coverage, `@vitest/coverage-v8`) and
  shown in the job summary. Report only: no minimum threshold for now.

## LLM integration (decision postponed)
The retrieval half of the pipeline (upload, chunk, embed, store, search) is built first and
needs no LLM. Until a provider is chosen:
- All LLM calls go through an `LLMProvider` interface (e.g. `generate_answer(question, chunks)`
  with a streaming variant). Code must not import a vendor SDK outside its provider module.
- Tests and local development use a fake provider; no test may call a real LLM API.
- Candidates: Claude via the Anthropic API (preferred), or a local model via Ollama for free dev.

Cost guardrails once a paid API is used:
- Hard monthly spend limit set in the provider console.
- Small/cheap model by default; model name configurable via environment variable.
- Cap retrieved context (top-k chunks, max chunk size) and `max_tokens` of the answer.
- Prompt caching for the static system prompt.
- Log token usage per request.

## Non-goals (for now)
Deployment to the cloud, mobile UI, OCR of scanned PDFs.
