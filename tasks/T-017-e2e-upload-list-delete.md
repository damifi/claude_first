---
id: T-017
title: Add Playwright E2E tests for uploading, listing and deleting documents
feature: F-004
status: done
area: frontend
depends_on: [T-013, T-016]
---

## Goal
Prove the whole flow works against the real stack (Vite → FastAPI → Postgres), including
persistence across a page reload, and that a backend rejection is shown to the user.

## Acceptance criteria
- [x] E2E test: upload a `.md` file with unique content → it appears in the "Documents" list
      with its file name → after `page.reload()` it is still listed → clicking
      "Delete <filename>" and accepting the confirm dialog removes it → after another reload it
      is still gone.
- [x] E2E test: uploading a `.pdf` file shows the alert
      "Only .txt and .md files are supported" (real backend response, no interception) and the
      list does not contain the file.
- [x] E2E test: when `GET /api/documents` is intercepted with `page.route` to return 500, the
      alert "Could not load documents." is shown.
- [x] Tests are independent and parallel-safe: unique file names/content per test (e.g. with a
      timestamp or random suffix), and every document a test creates is deleted again, even if
      an assertion fails (cleanup via the API in `afterEach` / `finally`).
- [x] The existing health-status E2E tests still pass.
- [x] `npm run e2e` passes locally with the Compose DB and in CI; `npm run lint` and
      `npm run format:check` pass.

## Notes
- Suggested file: `frontend/e2e/documents.spec.ts`. Create files in memory:
  `page.getByLabel('Choose a file').setInputFiles({ name, mimeType: 'text/markdown',
  buffer: Buffer.from(content) })`.
- Accept the confirm with `page.once('dialog', (d) => d.accept())` before clicking delete.
- Cleanup through `request` (Playwright `APIRequestContext`) against
  `http://localhost:8000/api/documents`.
- Route interception: match by pathname (see `health-status.spec.ts`), not a `**/api/**` glob.
- Relies on migrations running at backend startup (T-011); if the human decided otherwise
  (F-004 open question 2), the Playwright/CI setup must run `alembic upgrade head` first, which
  then belongs in this task.
- Out of scope: testing every validation case end-to-end (covered by backend unit tests).

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-30 orchestrator: implemented; reviewer APPROVE after 1 fix round(s)
