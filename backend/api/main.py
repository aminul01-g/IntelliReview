import logging
import os
import uuid
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import ValidationError as PydanticValidationError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from backend.api.database import Base, engine
from backend.api.limiter import limiter
from backend.api.routes import router
from backend.config.settings import settings

# Setup logging
logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL, logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB Tables
    logger.info("Initializing database tables...")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully.")
    except Exception as e:  # noqa: BLE001 - startup must continue even if the DB is unavailable.

        logger.error(f"Failed to initialize database tables: {e}")

    yield
    # Shutdown
    logger.info("Shutting down IntelliReview API...")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Enterprise-grade AI code review platform API",
    lifespan=lifespan,
)

# Rate Limiter Configuration
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Prometheus Auto-Instrumentation
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


# ── Global Exception Handler ──
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler to prevent leaking internal stack traces."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    logger.exception(f"Unhandled exception occurred. [request_id={request_id}]")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error. Please try again later.",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


# ── Pydantic Validation Error Handler ──
@app.exception_handler(PydanticValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: PydanticValidationError):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    logger.warning(f"Pydantic validation error. [request_id={request_id}] Errors: {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation error",
            "errors": exc.errors(),
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


# Include routes
app.include_router(router, prefix=settings.API_PREFIX, tags=["API"])


# ── Health Checks ──
@app.get("/health")
@limiter.limit("60/minute")
async def health_check(request: Request):
    """Root health verification endpoint."""
    return {"status": "healthy"}


# ── Serve Frontend SPA Static Assets ──
FRONTEND_DIST = "frontend/dist"


def resolve_within(root: str, relative: str) -> str | None:
    """Resolve *relative* under *root*, returning None if it escapes (CWE-22)."""
    root_real = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root_real, relative))
    if candidate == root_real or candidate.startswith(root_real + os.sep):
        return candidate
    return None


if os.path.exists(FRONTEND_DIST):
    logger.info(f"Frontend build folder found at {FRONTEND_DIST}. Enabling SPA hosting.")
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        # Prevent intercepting API prefixes or openapi JSON files
        api_prefix = settings.API_PREFIX.lstrip("/")
        if full_path.startswith((api_prefix, "docs", "openapi.json", "assets/")):
            raise HTTPException(status_code=404, detail="Not Found")

        # Serve static file from dist root (e.g. favicon.ico) if it exists.
        # Resolve against the dist root and reject path traversal: the raw
        # path must never escape frontend/dist (CWE-22).
        file_path = resolve_within(FRONTEND_DIST, full_path)
        if full_path and file_path and os.path.isfile(file_path):
            return FileResponse(file_path)

        # Fallback to SPA root index.html
        return FileResponse(
            os.path.join(FRONTEND_DIST, "index.html"),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
else:
    logger.warning(f"Frontend assets not found at {FRONTEND_DIST}. Running in API-only mode.")

    @app.get("/")
    async def root():
        return {
            "name": settings.APP_NAME,
            "status": "running",
            "message": "Frontend static assets not compiled. Running API-only server.",
        }


if __name__ == "__main__":
    uvicorn.run("backend.api.main:app", host="0.0.0.0", port=7860, reload=True)
