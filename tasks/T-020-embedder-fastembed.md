---
id: T-020
title: Add an Embedder interface with a fastembed implementation
feature: F-005
status: ready
area: backend
risk: normal
depends_on: []
---

## Goal
Turn chunk texts into 384-dimensional passage embeddings with the local fastembed model, behind
a small interface that tests can replace with a fake (no download, no model in unit tests).

## Acceptance criteria
- [ ] `fastembed` is a backend dependency (added with `uv add fastembed`; `uv.lock` updated).
- [ ] An `Embedder` interface exposes `dimension` (384) and
      `embed_passages(texts: list[str]) -> list[list[float]]` returning one vector of length
      `dimension` per input, in input order; `embed_passages([])` returns `[]` without loading the
      model.
- [ ] The fastembed implementation uses `BAAI/bge-small-en-v1.5` with passage embedding and loads
      the model lazily: constructing it or importing `backend.main` does not load or download the
      model (unit test with the model loader patched to record calls).
- [ ] The model is loaded at most once per process, even across several `embed_passages` calls
      and several `get_embedder()` calls (unit test with the loader patched).
- [ ] `get_embedder()` is usable as a FastAPI dependency and returns the same instance each time.
- [ ] A fake embedder for tests (fixture) is deterministic (same text → same vector), returns
      384-dimensional vectors, and different texts give different vectors.
- [ ] One test with the real model (marked `integration`): vectors have length 384, and the
      cosine similarity of "car" to "vehicle" is higher than of "car" to "banana".
- [ ] `uv run pytest -m "not integration"` neither downloads nor loads the model.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- Suggested: `backend/src/backend/embeddings.py`; fake embedder as a fixture in
  `backend/tests/conftest.py` so T-022 and T-024 can reuse it.
- fastembed's `TextEmbedding(model_name=...)` downloads into its default cache directory on
  first use; `passage_embed` yields numpy arrays (convert to `list[float]`).
- Check that `uv add fastembed` resolves for Python 3.13 (onnxruntime wheels). If it doesn't,
  stop and report instead of changing the Python version.
- Out of scope: query embeddings (F-006), configurable model name, CI caching of the model.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
