---
id: T-010
title: Show backend and database status indicator in the app header
feature: F-003
status: done
area: frontend
depends_on: [T-008, T-009]
---

## Goal
Show in the app header whether the backend and the database are reachable, using the health
client from T-009, so the user sees at a glance if the app can work.

## Acceptance criteria
- [x] `App` renders, inside the `banner` landmark, an element with accessible name
      "Service status" containing a backend line and a database line.
- [x] While the requests are pending, the lines read `Backend: checking…` and
      `Database: checking…`.
- [x] When `/api/health` returns 200 `{"status": "ok"}`, the backend line reads `Backend: ok`;
      when it fails (non-2xx or network error), it reads `Backend: unreachable`.
- [x] When `/api/health/db` returns 200 `{"database": "ok"}`, the database line reads
      `Database: ok`; for 503 `{"database": "unavailable"}` it reads `Database: unavailable`;
      for any other outcome (e.g. 502, network error) it reads `Database: unknown`.
- [x] The two lines update independently: with `/api/health` resolved and `/api/health/db` still
      pending, the indicator shows `Backend: ok` and `Database: checking…`.
- [x] Each endpoint is requested once per mount; no polling.
- [x] Unmounting the component aborts its in-flight requests (the `AbortSignal` passed to `fetch`
      is aborted) and causes no state update after unmount.
- [x] All tests mock the global `fetch` (component tests and the existing `App` tests); no real
      network calls.
- [x] manual: with `npm run dev` and the backend running, the header shows `Backend: ok`; with the
      DB stopped (`docker compose down`) it shows `Database: unavailable` after ~2 s; with the
      backend stopped it shows `Backend: unreachable` and `Database: unknown`.
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Suggested component: `frontend/src/components/StatusIndicator.tsx` (+ `.test.tsx`), rendered
  in the `<header>` in `App.tsx`. Use `fetchBackendStatus` / `fetchDatabaseStatus` from
  `src/api/health.ts` (T-009); call both in one `useEffect` on mount with one `AbortController`,
  don't await one before starting the other.
- Accessible name via `aria-label="Service status"` (query with
  `getByLabelText('Service status')` or `getByRole(..., { name: 'Service status' })`). Use
  `findByText` / `waitFor` for async updates. The ellipsis in "checking…" is the single
  character U+2026.
- Text conveys the state; optional small colour cue via CSS, not required.
- Update `src/App.test.tsx` from T-008 to stub `fetch` so it stays warning-free.
- Out of scope: polling/refresh button, timeouts, retries, any backend change.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 1 fix round(s) (minor test finding fixed on human request); manual criterion verified by reviewer by inspection only, human to confirm in the running app
- 2026-11-29 orchestrator: manual criterion confirmed by human in the running app
