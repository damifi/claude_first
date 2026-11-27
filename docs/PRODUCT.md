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
| LLM | Claude via Anthropic API (key in `backend/.env` as `ANTHROPIC_API_KEY`) | proposed |
| Embeddings | Local model via `fastembed` (free, no API key) | proposed |
| Vector store | SQLite + `sqlite-vec` (single file, no server) | proposed |
| Streaming | Server-Sent Events from FastAPI | proposed |

Proposed decisions may be revisited; record changes here with a short reason.

## Non-goals (for now)
Deployment to the cloud, mobile UI, OCR of scanned PDFs.
