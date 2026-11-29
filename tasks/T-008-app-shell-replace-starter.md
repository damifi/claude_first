---
id: T-008
title: Replace the Vite starter page with a minimal app shell
feature: F-003
status: done
area: frontend
depends_on: []
---

## Goal
Replace the Vite starter content with an empty Knowledge Q&A shell (header with the app name,
empty main area) that later features can build on.

## Acceptance criteria
- [x] Rendering `App` shows a level-1 heading with the text "Knowledge Q&A" inside a `banner`
      landmark (`<header>`).
- [x] Rendering `App` shows a `main` landmark that has no content (empty).
- [x] Rendering `App` shows none of the starter content: no "Get started" heading, no button
      (e.g. "Count is 0"), no links (e.g. "Explore Vite", "GitHub").
- [x] The starter tests in `src/App.test.tsx` are replaced by tests for the criteria above.
- [x] Starter-only files are deleted and no longer referenced: `src/assets/hero.png`,
      `src/assets/react.svg`, `src/assets/vite.svg`, `public/icons.svg`.
- [x] manual: `frontend/index.html` has `<title>Knowledge Q&amp;A</title>`.
- [x] `npm test`, `npm run lint`, `npm run format:check` and `npm run build` pass.

## Notes
- Files: `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/src/App.css`,
  `frontend/src/index.css`, `frontend/index.html`.
- Remove starter-only CSS (`.counter`, `.hero`, `#next-steps`, `#docs`, `#social`, `.ticks`,
  `#spacer`, oversized `h1`, `#root` fixed width/centring). Keep a minimal, neutral style; the
  CSS variables / dark-mode block may stay. Delete `App.css` if it ends up empty (and its import).
- Keep `public/favicon.svg` and `main.tsx` (StrictMode) as they are.
- Query by role in tests (`getByRole('banner')`, `getByRole('heading', { level: 1, name: ... })`,
  `getByRole('main')`); `toBeEmptyDOMElement()` for the empty main.
- Out of scope: the status indicator (T-009/T-010), routing, any backend change.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
