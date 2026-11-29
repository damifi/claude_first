---
id: T-015
title: Show the document list with a delete button per document
feature: F-004
status: done
area: frontend
depends_on: [T-014]
---

## Goal
Show all stored documents in the main area with name, size and upload time, and let the user
delete each one (with confirmation), using the client from T-014.

## Acceptance criteria
- [x] `App` renders in `<main>` a section with the heading "Documents" (`<h2>`) containing the
      document list.
- [x] While the list request is pending, "Loading documents…" is shown; with an empty result,
      "No documents yet."; when loading fails, an alert (`role="alert"`) reads
      "Could not load documents."
- [x] Each document is one list item showing its file name, its size (`512` → `"512 B"`,
      `1536` → `"1.5 KB"`, `1048576` → `"1024.0 KB"`) and its upload time formatted with the
      browser locale; items appear in the order returned by the API.
- [x] Each item has a button with accessible name "Delete <filename>" (e.g. "Delete notes.md").
- [x] Clicking it calls `window.confirm("Delete <filename>?")`; when confirmed, the document is
      deleted via the API and its item disappears; when cancelled, no request is sent and the
      item stays.
- [x] If the delete fails, an alert reads "Could not delete <filename>." and the item stays;
      the delete button of that item is disabled while its request is in flight.
- [x] The list is requested once per mount; unmounting aborts the pending list request without
      state updates afterwards.
- [x] Component and `App` tests mock `fetch` (or the API module) and stub `window.confirm`; no
      real network calls.
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Suggested: `frontend/src/components/Documents.tsx` (section, owns the documents state, loads
  the list) and `DocumentList.tsx` (presentational list + delete buttons), plus a small
  `formatSize` helper with its own tests. Keep the state in `Documents` so T-016 can add the
  upload form there and prepend new documents.
- Ellipsis in "Loading documents…" is U+2026. Use `findBy*` / `waitFor` for async updates and
  `userEvent` if already installed, otherwise `fireEvent`.
- Update `src/App.test.tsx` so it stays warning-free with the new section (stub the documents
  request).
- Out of scope: upload form (T-016), sorting/pagination, viewing content.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-30 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
