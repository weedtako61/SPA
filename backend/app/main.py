"""FastAPI application factory, middleware, routers, and maintenance lifecycle."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.config import settings
from app.database import dispose_database
from app.logging_config import configure_logging
from app.routers.admin import router as admin_router
from app.routers.admin_auth import router as admin_auth_router
from app.routers.public import router as public_router
from app.security.errors import install_error_handlers
from app.security.headers import SecurityHeadersMiddleware
from app.security.rate_limit import limiter
from app.services.background import maintenance_loop

configure_logging()
media_directory = Path(settings.media_root)
media_directory.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    del application
    worker = asyncio.create_task(maintenance_loop(), name="aquaspa-maintenance")
    try:
        yield
    finally:
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass
        await dispose_database()


app = FastAPI(
    title="AQUASPA API",
    description="Публичный API и административный интерфейс премиального SPA-комплекса.",
    version=__version__,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)
app.state.limiter = limiter
install_error_handlers(app)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Idempotency-Key",
        "X-CSRF-Token",
        "X-Login-Email",
    ],
)

app.include_router(public_router, prefix="/api/v1")
app.include_router(admin_auth_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.mount("/media", StaticFiles(directory=str(media_directory)), name="media")


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Lightweight liveness endpoint without exposing internal configuration."""

    return {"status": "ok", "service": "aquaspa-api"}
