---
id: T-019
title: Split document text into overlapping chunks
feature: F-005
status: ready
area: backend
risk: low
depends_on: []
---

## Goal
A pure function that splits a document's text into passages of at most 200 words, cut at
paragraph/heading boundaries where possible, with a 40-word overlap, following the chunking rules
in `docs/features/F-005-indexing-chunk-embed-store.md`.

## Acceptance criteria
- [ ] `split_into_chunks("")` and whitespace-only text return `[]`.
- [ ] A text with at most 160 words returns exactly one chunk equal to the trimmed text with
      `\r\n` normalized to `\n` (blank lines between paragraphs become `\n\n`).
- [ ] No chunk has more than 200 words (words = whitespace-separated tokens).
- [ ] Every chunk after the first starts with the last `min(40, n)` words of the previous chunk
      (`n` = words in the previous chunk); the first chunk has no overlap.
- [ ] No word is lost or reordered: dropping the overlap words from every chunk after the first
      and concatenating the words of all chunks gives exactly the document's words, in order
      (checked for at least: many short paragraphs, one paragraph of 500+ words, mixed).
- [ ] With paragraphs (blank-line separated) of at most 160 words each, no paragraph is split:
      the new part of every chunk consists of whole paragraphs.
- [ ] A Markdown heading line (`#`..`######` + space) starts a new block even without a blank
      line before it: for `<150 words>\n# Heading\n<100 words>` the second chunk's new part
      starts with `# Heading`.
- [ ] A paragraph of more than 160 words is cut into pieces of 160 new words (the last piece may
      be shorter).
- [ ] Inside the new part, whole paragraphs keep their original line breaks (e.g. a Markdown list
      keeps its `\n`s).
- [ ] The same input always gives the same output.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Suggested: `backend/src/backend/chunking.py` with `split_into_chunks(text: str) -> list[str]`
  and module constants `MAX_NEW_WORDS = 160`, `OVERLAP_WORDS = 40`.
- No DB, no embeddings, no new dependencies. Unit tests only.
- The exact numbers are an open question in the spec; keep them as constants so the decision is a
  one-line change.
- Out of scope: token-based limits, sentence splitting, using the chunker anywhere (T-022).

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
