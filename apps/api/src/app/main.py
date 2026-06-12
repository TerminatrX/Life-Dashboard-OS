from fastapi import FastAPI

from app.core.config import get_settings

app = FastAPI(title="Life Dashboard OS API", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness probe: the process is up and serving requests."""
    settings = get_settings()
    return {"status": "ok", "env": settings.env, "version": app.version}
