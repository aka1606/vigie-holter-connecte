"""Application FastAPI de Vigie."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text

from .config import get_settings
from .db import SessionLocal, get_engine, init_db, utcnow
from .routers import admin, auth, care, internal, journal
from .services import monitoring

log = logging.getLogger("vigie")


def _run_tick() -> None:
    """Une passe des tâches de surveillance. Avec PostgreSQL, un verrou consultatif garantit
    qu'une seule instance de l'API l'exécute, même avec plusieurs workers."""
    db = SessionLocal()
    try:
        if db.bind.dialect.name == "postgresql":
            if not db.execute(text("SELECT pg_try_advisory_xact_lock(4243)")).scalar():
                return
        monitoring.tick(db, utcnow())
        db.commit()
    except Exception:  # une erreur ne doit pas arrêter la surveillance
        db.rollback()
        log.exception("tâche périodique en échec")
    finally:
        db.close()


async def _jobs_loop():
    while True:
        await asyncio.sleep(30)
        # Base de données et SMTP sont bloquants : on les sort de la boucle asyncio.
        await asyncio.to_thread(_run_tick)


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
    if request.url.path.startswith("/api/"):
        h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    elif not (_dev and request.url.path in ("/docs", "/openapi.json")):
        h["Content-Security-Policy"] = WEB_CSP
    if get_settings().cookie_secure:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


FIELD_HINT = {"low": "La limite basse doit être entre 30 et 100 bpm.",
              "high": "La limite haute doit être entre 80 et 220 bpm."}


@app.exception_handler(RequestValidationError)
async def readable_validation(request: Request, exc: RequestValidationError):
    """Message d'erreur en français, lisible par le médecin, au lieu du détail technique."""
    err = exc.errors()[0] if exc.errors() else {}
    field = (err.get("loc") or [""])[-1]
    msg = FIELD_HINT.get(field) or str(err.get("msg", "Saisie invalide.")).removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"detail": msg[0].upper() + msg[1:]})


for r in (auth.router, care.router, journal.router, admin.router, internal.router):
    app.include_router(r, prefix="/api/v1")


WEB_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
           "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
WEB_DIR = Path(os.getenv("VIGIE_WEB_DIR", Path(__file__).resolve().parents[2] / "web" / "dist"))


@app.get("/api/v1/health")
def health():
    get_engine()
    return {"ok": True}


# Site du médecin (fichiers construits par Vite). En production, un reverse proxy peut les servir à la place.
if WEB_DIR.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        target = (WEB_DIR / path).resolve()
        if path and target.is_file() and WEB_DIR.resolve() in target.parents:  # pas de sortie du dossier
            return FileResponse(target)
        return FileResponse(WEB_DIR / "index.html")
