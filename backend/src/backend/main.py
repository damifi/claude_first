from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from backend.db import check_database, get_engine

app = FastAPI(title="claude_first API")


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
