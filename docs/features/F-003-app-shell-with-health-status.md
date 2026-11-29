# F-003: Minimal app shell with backend/database health status

## Goal
Replace the Vite starter page with a minimal, empty shell for the Knowledge Q&A app that upcoming
features (upload, document list, questions) can plug into, and show at a glance whether the
backend and the database are reachable, using the existing `GET /api/health` and
`GET /api/health/db` endpoints.

## Backend contract (existing, unchanged)
Checked in `backend/src/backend/main.py` and its tests:
- `GET /api/health` → always `200 {"status": "ok"}` while the backend runs; never touches the DB.
- `GET /api/health/db` → `200 {"database": "ok"}` when `SELECT 1` succeeds,
  `503 {"database": "unavailable"}` when it fails (no exception text). When Postgres is down the
  check takes about 2 s (connect timeout) before the 503 arrives.
- When the backend itself is down, requests go through the Vite dev proxy and fail with a
  proxy error status (5xx) or a network error in the browser; neither has the JSON shapes above.

## User-visible behavior
- The page shows a header containing the app name **"Knowledge Q&A"** as the top-level heading
  (`<h1>`), and a main area (`<main>` landmark) that is empty for now.
- None of the Vite starter content remains (no "Get started" heading, counter button, Vite/React
  logos, documentation or social links).
- The browser tab title is "Knowledge Q&A".
- The header contains a small status indicator (an element labelled "Service status") with two
  lines of text, one for the backend and one for the database:

  | Situation | Backend line | Database line |
  |---|---|---|
  | Request still pending | `Backend: checking…` | `Database: checking…` |
  | `/api/health` → 200 with `{"status": "ok"}` | `Backend: ok` | – |
  | `/api/health` → anything else (non-2xx, unexpected body, network error) | `Backend: unreachable` | – |
  | `/api/health/db` → 200 with `{"database": "ok"}` | – | `Database: ok` |
  | `/api/health/db` → 503 with `{"database": "unavailable"}` | – | `Database: unavailable` |
  | `/api/health/db` → anything else (other status, unexpected body, network error) | – | `Database: unknown` |

- Both checks start once when the page loads and run independently: a slow database check
  (≈2 s when Postgres is down) does not delay the backend line.
- The state is conveyed by text, not only by colour (colour styling is optional).
- No automatic refresh; reloading the page re-checks.

## Out of scope
- Polling, retry, or a manual "refresh" button for the status.
- Routing, navigation, layout for future features, a design system or component library.
- Any backend change (endpoints, CORS, response models).
- New favicon or branding beyond the app name text.
- E2E tests against a real backend.

## Technical approach
- **T-008 shell**: rewrite `frontend/src/App.tsx` to render `<header>` with `<h1>Knowledge Q&A</h1>`
  and an empty `<main>`. Delete starter-only assets (`src/assets/hero.png`, `react.svg`,
  `vite.svg`, `public/icons.svg`) and starter-only CSS (`App.css` rules, unused `index.css`
  rules such as `.counter`, `#social`, large `h1` sizing, `#root` centring). Keep
  `public/favicon.svg`. Set `<title>` in `frontend/index.html`. Replace the starter tests in
  `src/App.test.tsx`.
- **T-009 health client**: a small module `frontend/src/api/health.ts` with two async functions,
  e.g. `fetchBackendStatus(signal?)` → `'ok' | 'unreachable'` and
  `fetchDatabaseStatus(signal?)` → `'ok' | 'unavailable' | 'unknown'`. They call `fetch` with the
  relative URLs `/api/health` and `/api/health/db` (proxied by Vite), never throw, and map every
  response/failure to one of those values per the table above. Unit-tested with a mocked global
  `fetch` (`vi.stubGlobal('fetch', vi.fn())` or `vi.spyOn(globalThis, 'fetch')`); no MSW.
- **T-010 indicator**: a `StatusIndicator` component (e.g. `src/components/StatusIndicator.tsx`)
  that calls both functions in a `useEffect` on mount, holds `'checking'` until each resolves,
  and renders the two text lines inside an element with `aria-label="Service status"`. It aborts
  in-flight requests on unmount (`AbortController`), which also keeps React StrictMode's double
  mount in dev clean. `App` renders it inside the header. Component and `App` tests mock `fetch`.
- No new dependencies.

## Risks
- **StrictMode double effects** in dev fire each request twice; harmless, but state updates after
  unmount must be avoided (abort + ignore).
- **jsdom and relative URLs**: tests must mock `fetch`; a real `fetch('/api/health')` in jsdom
  would fail or hit the network.
- **App test after T-010**: once `App` renders the indicator, `App` tests must stub `fetch` too,
  otherwise they produce unhandled rejections or act() warnings.
- **Hanging backend**: if the backend accepts the connection but never answers, the line stays
  "checking…" indefinitely (no client timeout planned; see open questions).

## Open questions (resolved 2026-11-29: human approved the proposed defaults)
1. **App name**: proposed "Knowledge Q&A" (from the feature idea). Alternative: "Personal
   Knowledge Q&A" (title of `docs/PRODUCT.md`).
2. **Database line when the backend is down**: proposed `Database: unknown` (we can't tell).
   Alternative: also show `unavailable`.
3. **Client-side timeout**: proposed none. Alternative: abort after e.g. 5 s and show
   `unreachable` / `unknown`.
4. **Refresh**: proposed check once per page load. Alternative: periodic polling (e.g. every
   30 s), which would be a follow-up task.
