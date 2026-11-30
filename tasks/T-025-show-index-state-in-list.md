---
id: T-025
title: Show each document's index state and chunk count in the list
feature: F-005
status: ready
area: frontend
risk: low
depends_on: [T-023]
---

## Goal
The document list shows "indexed, 12 chunks" / "indexed, 1 chunk" / "not indexed" per document,
using the new `chunk_count` and `indexed_at` fields.

## Acceptance criteria
- [ ] The `Document` type has `chunkCount: number` and `indexedAt: string | null`, mapped from
      `chunk_count` / `indexed_at` in `listDocuments` and `uploadDocument`.
- [ ] A response item where `chunk_count` is not a number, or `indexed_at` is neither a string nor
      `null`, is treated as invalid like other malformed items today (list → load error; upload →
      generic upload error).
- [ ] Each row shows `indexed, <n> chunks` when `indexedAt` is set and `chunkCount` ≠ 1
      (including `indexed, 0 chunks`), `indexed, 1 chunk` for exactly one chunk, and
      `not indexed` when `indexedAt` is `null`.
- [ ] After a successful upload the new first row shows the index state from the `201` response
      (e.g. `indexed, 3 chunks`) without reloading the list.
- [ ] A failed upload with `500 {"detail": "Could not index the document"}` shows exactly that
      text in the alert and adds no row.
- [ ] Interleaving: an upload that completes **before** the initial list load returns → after
      both, the uploaded document appears exactly once, with its index state, and the listed
      documents appear too.
- [ ] Interleaving: an upload still in flight when the initial list load **fails** → after the
      upload succeeds, "Could not load documents." is still shown and the uploaded document is
      listed with its index state.
- [ ] Interleaving: a delete of another document that completes while an upload is in flight →
      after both, the deleted row is gone and the uploaded document is the first row with its
      index state.
- [ ] Tests mock `fetch` (or the API module); no real network calls.
- [ ] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- `frontend/src/api/documents.ts` (`toDocument`), `frontend/src/components/DocumentList.tsx`,
  tests next to them (`documents.test.ts`, `Documents.test.tsx`); update existing fixtures to the
  new fields.
- The interleaving criteria pin existing behavior that a slower (indexing) upload makes more
  likely; if one fails, fix it minimally in `Documents.tsx`.
- Out of scope: an "indexing…" state, a re-index button, showing chunk texts, the hardening items
  from retro F-004 item 4, extracting a shared fetch helper.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
