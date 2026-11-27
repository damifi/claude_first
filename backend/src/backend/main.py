from fastapi import FastAPI

app = FastAPI(title="claude_first API")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Liveness check used by the frontend and CI."""
    return {"status": "ok"}
