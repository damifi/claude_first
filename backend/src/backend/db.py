from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings


def create_db_engine(settings: Settings) -> Engine:
    """Build an engine from settings. Does not connect."""
    connect_args: dict[str, Any] = {}
    if settings.database_url.startswith("postgres"):
        connect_args["connect_timeout"] = 2
    return create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings())


def check_database(engine: Engine) -> bool:
    """Return True if `SELECT 1` succeeds; never raises on database errors."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False
    return True


def ensure_vector_extension(engine: Engine) -> None:
    """Enable the pgvector extension (idempotent)."""
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))


def get_session() -> Iterator[Session]:
    session = Session(get_engine())
    try:
        yield session
    finally:
        session.close()
