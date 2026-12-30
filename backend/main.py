"""Lumen v1.1.0 — Standalone Offline-First FastAPI Application (Zero External CDN)."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import backup_routes
from . import config
from . import demo_seed
from . import feed_routes
from . import plans_routes
from . import prefs_routes
from . import search_routes
from . import security
from . import tasks_routes
from . import workflow_routes

app = FastAPI(
    title=config.APP_TITLE,
    version=config.APP_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(security.LoopbackSecurityMiddleware)
app.include_router(tasks_routes.router)
app.include_router(plans_routes.router)
app.include_router(feed_routes.router)
app.include_router(search_routes.router)
app.include_router(prefs_routes.router)
app.include_router(backup_routes.router)
app.include_router(demo_seed.router)
app.include_router(workflow_routes.router)

_vendor_vue = config.FRONTEND_DIR / "vendor" / "vue.global.prod.js"


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    return {
        "ok": True,
        "app": "research-hub-studio",
        "version": config.APP_VERSION,
        "boot_id": config.SERVER_BOOT_ID,
    }


@app.get("/vendor/vue.global.prod.js")
def serve_vue_vendor() -> FileResponse:
    if not _vendor_vue.is_file():
        raise HTTPException(status_code=404, detail="Offline Vue bundle missing")
    return FileResponse(_vendor_vue, media_type="application/javascript")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(config.FRONTEND_DIR / "index.html")


if config.FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(config.FRONTEND_DIR)), name="static")
