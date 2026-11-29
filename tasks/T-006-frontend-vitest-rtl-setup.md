---
id: T-006
title: Set up Vitest + React Testing Library with an example App test
feature: F-002
status: done
area: frontend
depends_on: []
---

## Goal
Give the frontend a one-shot test command (`npm test`) running component tests in jsdom with
React Testing Library, proven by one example test for the existing `App` component, so later
frontend tasks can be done test-first.

## Acceptance criteria
- [x] `src/App.test.tsx` exists and contains at least these tests:
      - rendering `App` shows a heading with the text "Get started" (queried by role `heading`);
      - the button initially reads "Count is 0"; after one user click it reads "Count is 1".
- [x] `npm test` (from `frontend/`) runs the tests once without watch mode, needs no browser,
      dev server or backend, and exits with code 0 when all tests pass.
- [x] `npm test` exits non-zero when a test fails (verify manually once by temporarily breaking
      an assertion; do not commit the broken test).
- [x] Tests use jsdom as environment and jest-dom matchers (e.g. `toBeInTheDocument`) are
      available and type-checked.
- [x] `npm run build` passes, including type-checking `src/App.test.tsx` (no `any`/ts-ignore
      workarounds).
- [x] `npm run lint` passes.
- [x] `CLAUDE.md` command table: frontend "Tests" cell shows `npm test` instead of
      "_(not set up yet)_"; a short note says test files live next to the code as
      `src/**/*.test.tsx`.
- [x] `docs/PRODUCT.md` "Test strategy" has a line for frontend component tests
      (Vitest + React Testing Library + jsdom; no E2E yet).
- [x] The `App` component itself is unchanged.

## Notes
- **How TDD applies here (tooling task)**: the test-writer writes `src/App.test.tsx` first,
  using explicit imports (`import { describe, it, expect } from 'vitest'`,
  `render/screen` from `@testing-library/react`, `userEvent` from `@testing-library/user-event`).
  The red state is "`npm test` does not exist / cannot run". The implementer then installs and
  configures the tooling until `npm test` is green. Reviewer checks the commands' exit codes.
- Dev deps: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/dom`,
  `@testing-library/jest-dom`, `@testing-library/user-event` (`npm install -D ...`).
- Choose a Vitest version compatible with **Vite 8**; confirm `tsc -b` works with **TS ~7.0**.
- Configure Vitest in `frontend/vite.config.ts` (`test: { environment: 'jsdom', setupFiles: [...] }`),
  e.g. via `/// <reference types="vitest/config" />`. Keep the existing `/api` proxy untouched.
- Setup file `src/test/setup.ts`: `import '@testing-library/jest-dom/vitest'` and
  `afterEach(cleanup)` (needed because globals are off).
- Make jest-dom matcher types visible to `tsconfig.app.json` (e.g. via the setup import being
  part of the `src` program, or adding to `types`). Don't enable Vitest globals.
- Script: `"test": "vitest run"`. No watch/coverage/UI scripts (out of scope).
- Out of scope: Prettier (T-007), E2E, CI, coverage, API mocking.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
