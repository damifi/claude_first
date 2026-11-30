---
id: T-021
title: Add the chunks table and documents.indexed_at via a migration
feature: F-005
status: ready
area: backend
risk: normal
depends_on: []
---

## Goal
Create the storage for chunks and their vectors (pgvector), deleted together with their document
by the database, plus an `indexed_at` column marking indexed documents.

## Acceptance criteria
- [ ] `pgvector` is a backend dependency (`uv add pgvector`; `uv.lock` updated).
- [ ] A `Chunk` ORM model and Alembic revision `0002` (down_revision `0001`) create table
      `chunks` as specified in the F-005 spec: `id` identity PK, `document_id` not null FK to
      `documents.id` with `ON DELETE CASCADE`, `chunk_index` not null, `content` text not null,
      `embedding` `vector(384)` not null, unique (`document_id`, `chunk_index`), an index on
      `document_id`.
- [ ] The migration creates an HNSW index on `chunks.embedding` with `vector_cosine_ops`
      (integration test reads `pg_indexes` and checks `USING hnsw` and `vector_cosine_ops`).
- [ ] `documents` gets a nullable `indexed_at timestamptz` column; rows existing before the
      upgrade have `indexed_at IS NULL` afterwards (integration test: insert a document at
      revision `0001`, upgrade, check).
- [ ] Integration test: a chunk with a 384-dim vector can be inserted and read back with the same
      values; a vector of another length is rejected by the database.
- [ ] Integration test: deleting a document with a Core `delete(Document)` (as `delete_document`
      does) removes its chunks; chunks of other documents remain.
- [ ] Inserting a second chunk with the same (`document_id`, `chunk_index`) fails (integration).
- [ ] `alembic downgrade 0001` drops `chunks` and `documents.indexed_at`; upgrading again works
      (integration). `uv run alembic check` reports no differences between models and migrations.
- [ ] Integration tests leave no rows behind and end at revision `head`.
- [ ] Existing unit tests using `Base.metadata.create_all` on SQLite still pass.
- [ ] `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.

## Notes
- `backend/src/backend/models.py` (`pgvector.sqlalchemy.Vector(384)`), new file in
  `backend/src/backend/migrations/versions/`. Use a shared constant for 384 (e.g. from
  `embeddings.py` if T-020 is merged, otherwise a constant in `models.py`).
- HNSW via `sa.Index(..., postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"})`.
- The `vector` extension is created by `ensure_vector_extension` before migrations run.
- SQLite ignores foreign keys by default: prove the cascade on Postgres.
- No endpoint changes in this task (T-022/T-023). Look at `test_migrations_integration.py` for how
  migrations are tested today.

## Log
- 2026-11-30 planner: created
- 2026-11-30 orchestrator: approved by human
