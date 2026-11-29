# F-002: Frontend test setup (Vitest + React Testing Library) and Prettier format check

## Goal
Make the frontend ready for test-driven UI work by agents: a one-shot test command that runs
component tests in a simulated DOM, one working example test, and an automated formatting check.
Today `CLAUDE.md` lists frontend "Tests" and "Format" as "_(not set up yet)_", so the
test-writer → implementer → reviewer flow cannot be applied to frontend tasks.

## User-visible behavior (developer-facing)
All commands run from `frontend/`.
- `npm test` runs all frontend tests **once** (no watch mode), prints a result summary, and exits
  with code 0 when all tests pass and non-zero when any test fails. It needs no browser, no
  running dev server and no backend.
- Test files live next to the code they test as `src/**/*.test.tsx` / `src/**/*.test.ts`.
- One example test exists for the existing `App` component (`src/App.test.tsx`), showing the
  intended style: render the component, query by accessible role/text, simulate a user
  interaction, assert on the visible result.
- `npm run format` rewrites frontend files with Prettier; `npm run format:check` reports
  unformatted files and exits non-zero if any exist, without changing files.
- `npm run lint` and `npm run build` keep working and stay green; test files are type-checked by
  `npm run build` like any other source file.
- `CLAUDE.md` command table lists the new frontend Tests and Format commands (and the format
  check), replacing "_(not set up yet)_".

## Out of scope
- End-to-end/browser tests (Playwright, Cypress).
- CI pipelines (GitHub Actions etc.) and pre-commit hooks.
- Coverage reporting or coverage thresholds.
- Formatting the backend (it already uses `ruff format`).
- Any change to the App's behavior or look; the starter `App` stays as is (apart from Prettier
  reformatting, if any).
- Mocking the backend API (MSW etc.); comes with the first frontend feature that calls `/api`.

## Technical approach
- **Test runner**: Vitest, configured in the existing `vite.config.ts` (`test` block; use
  `/// <reference types="vitest/config" />` or `defineConfig` from `vitest/config`) so it reuses
  the React plugin. `environment: 'jsdom'`, a setup file `src/test/setup.ts` that imports
  `@testing-library/jest-dom/vitest` (adds matchers like `toBeInTheDocument`) and calls
  `cleanup()` after each test if globals are off.
- **Libraries (dev deps)**: `vitest`, `jsdom`, `@testing-library/react`,
  `@testing-library/dom`, `@testing-library/jest-dom`, `@testing-library/user-event`.
- **Explicit imports, no globals**: tests import `describe/it/expect` from `vitest`. This keeps
  `tsconfig.app.json` free of global test types. The jest-dom matcher types come from importing
  the setup module's type augmentation (e.g. add `@testing-library/jest-dom` to the app tsconfig
  `types`, or a `src/test/vitest.d.ts`), so `npm run build` type-checks test files cleanly.
- **Scripts**: `"test": "vitest run"`. (Watch mode remains available via `npx vitest`; no extra
  script.)
- **Static assets in tests**: `App` imports `.png`/`.svg`/`.css`; Vitest handles these via Vite,
  no manual mocks expected.
- **Prettier**: dev dep `prettier`, config file `frontend/.prettierrc.json` matching the existing
  code style to minimize churn (`"semi": false`, `"singleQuote": true`; other options default),
  `frontend/.prettierignore` excluding `dist/`, `node_modules/`, `package-lock.json`.
  Scripts: `"format": "prettier --write ."`, `"format:check": "prettier --check ."`.
  The task applies `npm run format` once so `format:check` passes on the current tree.
- **Docs**: `CLAUDE.md` command table updated per task; `docs/PRODUCT.md` "Test strategy" gains
  a line for frontend unit/component tests (Vitest + RTL + jsdom, no E2E yet).
- **How the agent flow applies** (tooling feature): the "tests" for these tasks are (a) the
  commands themselves with their exit codes and (b) the example `App` test. The test-writer
  writes `src/App.test.tsx` first (it fails/cannot run until the runner is installed — that is
  the expected red state); the implementer adds the tooling until `npm test` is green.
  For the Prettier task there is no new test file; the acceptance criteria are checked by running
  `npm run format:check` (including a negative check on a deliberately misformatted scratch file).

## Risks
- **Version compatibility**: the project uses Vite 8 and TypeScript ~7.0. The implementer must
  pick a Vitest major that supports Vite 8 and verify `tsc -b` still passes with test files and
  jest-dom types included.
- **Line endings on Windows**: Prettier defaults to `endOfLine: "lf"`. With git
  `core.autocrlf=true`, checked-out files have CRLF and `format:check` would fail on every file.
  Proposed: set `"endOfLine": "auto"` in the frontend Prettier config (see open questions).
- **Prettier vs oxlint**: oxlint has no stylistic rules enabled here, so no conflict expected;
  verify `npm run lint` stays green after reformatting.
- **jsdom gaps**: some browser APIs (e.g. `matchMedia`, `ResizeObserver`) are missing in jsdom;
  not needed for `App` today, add polyfills only when a future test needs them.

## Open questions (tasks assume the proposed default)
1. **Prettier style**: proposed `semi: false` + `singleQuote: true` to match the existing Vite
   starter code. Alternative: Prettier defaults (semicolons, double quotes) — causes a larger
   one-time reformat diff.
2. **Line endings**: proposed `endOfLine: "auto"` in `frontend/.prettierrc.json`. Alternative: a
   repo-level `.gitattributes` enforcing LF (affects the whole repo, incl. backend).
3. **`@testing-library/user-event`**: proposed to include it (recommended by RTL for realistic
   interactions). Alternative: only `fireEvent` from `@testing-library/react` (one dependency
   fewer).
4. **Prettier scope**: proposed whole `frontend/` (TS/TSX, CSS, JSON, HTML, MD) minus ignores.
   Alternative: only `src/**/*.{ts,tsx}`.
