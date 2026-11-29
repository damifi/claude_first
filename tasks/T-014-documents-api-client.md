---
id: T-014
title: Add a frontend client for listing, uploading and deleting documents
feature: F-004
status: done
area: frontend
depends_on: []
---

## Goal
Provide typed functions for the `/api/documents` endpoints (contract in F-004) so the UI
components (T-015, T-016) need no HTTP details of their own.

## Acceptance criteria
- [x] `listDocuments(signal?)` sends `GET /api/documents` (relative URL) and resolves to an
      array of `Document` (`id`, `filename`, `contentType`, `sizeBytes`, `uploadedAt`) for a
      200 response with the documented body.
- [x] `uploadDocument(file)` sends `POST /api/documents` with a `FormData` body containing the
      file in the field `file` and no manually set `Content-Type` header; for `201` it resolves
      to the created `Document`.
- [x] `deleteDocument(id)` sends `DELETE /api/documents/<id>`; it resolves for `204` and also
      for `404` (already gone).
- [x] For any other non-2xx status, each function rejects with an `ApiError` that exposes the
      status and the backend's `detail` string when the body is `{"detail": "<string>"}`
      (e.g. 415, 413, 409, 422 from upload), and `detail` undefined otherwise (non-JSON body,
      FastAPI's list-shaped validation `detail`).
- [x] A rejected `fetch` (network error) or a 2xx with an unexpected body makes the function
      reject with an `ApiError` without `detail`.
- [x] `listDocuments` passes its `AbortSignal` to `fetch`.
- [x] Unit tests cover every case above with a mocked global `fetch` (no real network, no MSW).
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Suggested module: `frontend/src/api/documents.ts` (+ `documents.test.ts`), styled like
  `src/api/health.ts`. Map the backend's snake_case fields to camelCase in one place.
- Can be built against the contract in `docs/features/F-004-upload-and-document-list.md` before
  the backend exists (fetch is mocked).
- Mock with `vi.stubGlobal('fetch', vi.fn())` returning `new Response(...)`; restore after each
  test. Inspect the request (`method`, `body instanceof FormData`, `formData.get('file')`).
- Out of scope: UI, retries, timeouts, upload progress.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 1 fix round(s)
