import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from backend.db import check_database, ensure_vector_extension, get_engine
from backend.documents import router as documents_router
from backend.migrations import run_migrations

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        engine = get_engine()
        ensure_vector_extension(engine)
        run_migrations(engine)
    except OperationalError as exc:
        logger.warning(
            "database unavailable at startup (%s); vector extension and migrations not applied",
            type(exc).__name__,
        )
    yield


app = FastAPI(title="claude_first API", lifespan=lifespan)
app.include_router(documents_router)


class DbHealth(BaseModel):
    database: Literal["ok", "unavailable"]


def db_is_reachable() -> bool:
    """Dependency: True if the database answers `SELECT 1`."""
    return check_database(get_engine())


@app.get("/api/health")
def health() -> dict[str, str]:
    """Liveness check used by the frontend and CI."""
    return {"status": "ok"}


@app.get(
    "/api/health/db",
    response_model=DbHealth,
    responses={503: {"model": DbHealth, "description": "Database unreachable"}},
)
def health_db(
    response: Response,
    reachable: Annotated[bool, Depends(db_is_reachable)],
) -> DbHealth:
    """Readiness check for the database."""
    if reachable:
        return DbHealth(database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DbHealth(database="unavailable")
