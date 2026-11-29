---
id: T-009
title: Add a frontend client that maps /api/health and /api/health/db to status values
feature: F-003
status: done
area: frontend
depends_on: []
---

## Goal
Provide two small, never-throwing functions that query the backend and database health endpoints
and turn every possible outcome into a simple status value, so the UI (T-010) needs no HTTP
error handling of its own.

## Acceptance criteria
- [x] `fetchBackendStatus()` requests `/api/health` (relative URL, GET) and resolves to `'ok'`
      when the response is 200 with JSON body `{"status": "ok"}`.
- [x] `fetchBackendStatus()` resolves to `'unreachable'` for: a non-2xx response (e.g. 500, 502),
      a 200 with an unexpected body (e.g. `{"status": "down"}` or non-JSON), and a rejected
      `fetch` (network error). It never rejects.
- [x] `fetchDatabaseStatus()` requests `/api/health/db` (relative URL, GET) and resolves to
      `'ok'` for 200 `{"database": "ok"}` and to `'unavailable'` for 503
      `{"database": "unavailable"}`.
- [x] `fetchDatabaseStatus()` resolves to `'unknown'` for: any other status (e.g. 500, 502),
      an unexpected body (a 200 whose body is not `{"database": "ok"}`, a 503 whose body is not
      `{"database": "unavailable"}`, a non-JSON body), and a rejected `fetch`. It never rejects.
- [x] Both functions accept an optional `AbortSignal` and pass it to `fetch`.
- [x] Unit tests cover every case above with a mocked global `fetch` (no real network, no MSW).
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Suggested module: `frontend/src/api/health.ts` with exported types, e.g.
  `type BackendStatus = 'ok' | 'unreachable'` and
  `type DatabaseStatus = 'ok' | 'unavailable' | 'unknown'`; tests in `src/api/health.test.ts`.
- Backend contract (see F-003): `/api/health` → `200 {"status":"ok"}`; `/api/health/db` →
  `200 {"database":"ok"}` or `503 {"database":"unavailable"}`. When the backend is down the Vite
  proxy answers with a 5xx or the fetch rejects.
- Mock with `vi.stubGlobal('fetch', vi.fn())` / `vi.spyOn(globalThis, 'fetch')` returning
  `new Response(JSON.stringify(...), { status })`; restore mocks after each test
  (`vi.unstubAllGlobals()` / `vi.restoreAllMocks()`).
- No timeout, retry or polling (out of scope). No UI in this task.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
