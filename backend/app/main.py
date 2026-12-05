"""FastAPI app: lifespan (runtime dirs, DB init, git SHA), /health, optional routers, SPA mount (D-007)."""
import importlib
import logging
import subprocess
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import REPO_ROOT, get_settings
from backend.app.db import db_ok, init_db

log = logging.getLogger(__name__)

# Each module may expose `router`; missing modules are skipped so stubs can land in any order.
# Teammates: append one line here for a new router module.
ROUTER_MODULES = [
    "backend.app.channels.meta",
    "backend.app.channels.twilio",
    "backend.app.channels.baileys",
    "backend.app.channels.sim",
    "backend.app.owner.auth",
    "backend.app.owner.api",
    "backend.app.events.sse",
    "backend.app.trace.api",
    "backend.app.outputs.api",
]


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def git_sha() -> str:
    return _git("rev-parse", "--short", "HEAD") or "unknown"


def git_dirty() -> bool:
    return bool(_git("status", "--porcelain"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    for d in settings.runtime_dirs:
        d.mkdir(parents=True, exist_ok=True)
    init_db()
    app.state.git_sha = git_sha()
    yield


def _include_routers(app: FastAPI) -> None:
    for name in ROUTER_MODULES:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as e:
            if e.name and name.startswith(e.name):
                continue  # module not written yet
            log.exception("router module %s failed to import", name)
            continue
        except Exception:
            log.exception("router module %s failed to import", name)
            continue
        router = getattr(module, "router", None)
        if router is not None:
            app.include_router(router)


def _mount_spa(app: FastAPI) -> None:
    dist = REPO_ROOT / "frontend" / "dist"
    index = dist / "index.html"
    if not index.is_file():
        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    # Registered last, so every API route wins over the SPA fallback.
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith(("api/", "webhook/")):
            raise HTTPException(status_code=404)
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)


def create_app() -> FastAPI:
    app = FastAPI(title="Kiryana Order Agent", lifespan=lifespan)

    @app.get("/health")
    async def health():
        ok = db_ok()
        body = {
            "status": "ok" if ok else "degraded",
            "db": "ok" if ok else "error",
            "git_sha": getattr(app.state, "git_sha", None) or git_sha(),
            "dirty": git_dirty(),
        }
        if not ok:
            raise HTTPException(status_code=503, detail=body)
        return body

    _include_routers(app)
    _mount_spa(app)
    return app


app = create_app()
