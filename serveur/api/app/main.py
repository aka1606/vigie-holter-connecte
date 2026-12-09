"""Application FastAPI de Vigie."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .config import get_settings
from .db import SessionLocal, get_engine, init_db, utcnow
from .routers import admin, auth, care, internal, journal
from .services import monitoring

log = logging.getLogger("vigie")


async def _jobs_loop():
    while True:
        await asyncio.sleep(30)
        db = SessionLocal()
        try:
            monitoring.tick(db, utcnow())
            db.commit()
        except Exception:  # une erreur ne doit pas arrêter la surveillance
            db.rollback()
            log.exception("tâche périodique en échec")
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(_jobs_loop()) if get_settings().jobs_enabled else None
    yield
    if task:
        task.cancel()


_dev = get_settings().dev
# La documentation interactive n'existe qu'en développement local.
app = FastAPI(title="Vigie", version="0.1.0", lifespan=lifespan, redoc_url=None,
              docs_url="/docs" if _dev else None, openapi_url="/openapi.json" if _dev else None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "no-referrer"
    h["Cache-Control"] = "no-store"  # aucune donnée de santé dans le cache du navigateur
    if not (_dev and request.url.path in ("/docs", "/openapi.json")):
        h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if get_settings().cookie_secure:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


for r in (auth.router, care.router, journal.router, admin.router, internal.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/api/v1/health")
def health():
    get_engine()
    return {"ok": True}
