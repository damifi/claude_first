---
id: T-016
title: Add an upload form for .txt/.md files above the document list
feature: F-004
status: done
area: frontend
depends_on: [T-015]
---

## Goal
Let the user pick a `.txt` or `.md` file and upload it; on success the document appears at the
top of the list, on failure the backend's reason is shown.

## Acceptance criteria
- [x] The "Documents" section contains a file input with label "Choose a file" and
      `accept=".txt,.md"`, and a button "Upload".
- [x] "Upload" is disabled while no file is chosen; while an upload is in progress it is
      disabled and reads "Uploading…".
- [x] On a successful upload (`201`), the returned document is shown as the first list item
      (without reloading the list), the file input is cleared, and any previous error message
      disappears.
- [x] On a failed upload with a backend `detail` (e.g. 415, 413, 409, 422), an alert
      (`role="alert"`) shows exactly that text, e.g. "Only .txt and .md files are supported".
- [x] On a failure without a usable `detail` (network error, 5xx from the proxy, validation
      error list), the alert reads "Upload failed. Please try again."
- [x] If the list was empty, "No documents yet." is replaced by the new document after upload.
- [x] Tests mock `fetch` (or the API module); no real network calls.
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Suggested: `frontend/src/components/UploadForm.tsx` (+ test) with an `onUploaded(document)`
  callback; `Documents.tsx` (T-015) renders it above the list and prepends the document.
- Uses `uploadDocument` / `ApiError` from `src/api/documents.ts` (T-014).
- Clearing the input: reset the form or the input's `value`; in tests, choose files with
  `userEvent.upload` or `fireEvent.change(input, { target: { files: [file] } })`.
- Ellipsis in "Uploading…" is U+2026.
- Out of scope: client-side size/type checks beyond `accept`, multiple files, drag & drop,
  progress bar.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-30 orchestrator: implemented; reviewer APPROVE after 2 fix round(s)
- 2026-11-30 orchestrator: CI AI review minor (load error hidden after upload following a failed load) fixed in fix round 2; reviewer round 3 APPROVE
