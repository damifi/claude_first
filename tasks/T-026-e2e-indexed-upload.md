---
id: T-026
title: E2E - an uploaded document shows as indexed with its chunk count
feature: F-005
status: ready
area: frontend
risk: low
depends_on: [T-024, T-025]
---

## Goal
Prove the whole indexing path on the real stack (Vite → FastAPI → real fastembed model →
Postgres/pgvector): a new upload appears as indexed, and stays so after a reload.

## Acceptance criteria
- [ ] Playwright: uploading a unique `.md` file of ~400 words (several paragraphs) shows its row
      with `indexed, <n> chunks` where `n` ≥ 2, and after a page reload the row shows the same
      text.
- [ ] The test reads `GET /api/documents` and checks that the document's `chunk_count` equals `n`
      and `indexed_at` is set.
- [ ] Deleting the document (existing flow) removes the row; the test leaves no documents behind
      (existing `afterEach` cleanup by unique name).
- [ ] The assertion right after the upload allows for the first-time model download (explicit
      timeout of at least 60 s on that step only).
- [ ] Error flow with `page.route`: `POST /api/documents` fulfilled with
      `500 {"detail": "Could not index the document"}` shows that alert text and no new row.
- [ ] `npm run e2e`, `npm run lint` and `npm run format:check` pass.

## Notes
- Extend `frontend/e2e/documents.spec.ts` (or a new `indexing.spec.ts`); route matching by
  pathname as in the existing tests.
- No changes to `.github/workflows/`: the model is downloaded per CI run for now (spec open
  question 5).
- Out of scope: checking vectors in the DB from Playwright (backend integration tests cover it).

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
