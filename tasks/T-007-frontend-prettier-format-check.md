---
id: T-007
title: Add Prettier with format and format:check scripts to the frontend
feature: F-002
status: done
area: frontend
depends_on: [T-006]
---

## Goal
Add an automated formatting standard for the frontend so agents and humans produce consistently
formatted code and a single command can verify it.

## Acceptance criteria
- [x] `npm run format:check` (from `frontend/`) exits with code 0 on the committed tree and does
      not modify any file.
- [x] `npm run format:check` exits non-zero and names the file when a misformatted file exists
      under `frontend/` (verify once with a scratch file, e.g. `src/tmp.ts` containing
      `const  x = {a:1}`; delete it afterwards, do not commit it).
- [x] `npm run format` rewrites misformatted files so that `format:check` passes afterwards.
- [x] `dist/`, `node_modules/` and `package-lock.json` are not checked or rewritten.
- [x] `format:check` passes on a Windows checkout (no failures caused only by CRLF line endings).
- [x] `npm test`, `npm run lint` and `npm run build` still pass after the one-time reformat.
- [x] `CLAUDE.md` command table: frontend "Format" cell shows `npm run format`, and the format
      check `npm run format:check` is documented (e.g. in the same cell or a new "Format check"
      row), replacing "_(not set up yet)_".

## Notes
- **How TDD applies here (tooling task)**: there is no new test file. The "tests" are the
  commands above with their exit codes, including the negative check with a misformatted scratch
  file. The test-writer step can be a no-op that records these command checks; the reviewer runs
  them.
- Dev dep: `prettier` (`npm install -D prettier`).
- `frontend/.prettierrc.json`: `{ "semi": false, "singleQuote": true, "endOfLine": "auto" }`
  (proposed defaults, see F-002 open questions 1 and 2); everything else Prettier defaults.
- `frontend/.prettierignore`: `dist`, `node_modules`, `package-lock.json`.
- Scripts: `"format": "prettier --write ."`, `"format:check": "prettier --check ."`.
- Run `npm run format` once and commit the result in the same PR; keep any reformatting diff
  limited to whitespace/quotes/semicolons (no logic changes).
- Depends on T-006 so the new test/setup files are formatted too and to avoid conflicting edits
  to `package.json` and `CLAUDE.md`.
- Out of scope: backend formatting, pre-commit hooks, CI, oxlint rule changes.

## Log
- 2026-11-29 planner: created
- 2026-11-29 orchestrator: approved by human
- 2026-11-29 orchestrator: implemented; reviewer APPROVE after 0 fix round(s)
