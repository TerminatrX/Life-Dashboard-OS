from fastapi import FastAPI

from app.core.config import get_settings
from app.modules.auth.router import system_router, user_router
from app.modules.domain.tasks_router import router as tasks_router
from app.modules.ingest.router import router as google_router

app = FastAPI(title="Life Dashboard OS API", version="0.1.0")

app.include_router(user_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(google_router, prefix="/api/v1")
app.include_router(system_router, prefix="/internal")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness probe: the process is up and serving requests."""
    settings = get_settings()
    return {"status": "ok", "env": settings.env, "version": app.version}
