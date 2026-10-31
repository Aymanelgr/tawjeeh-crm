from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.api.routers.media import router as media_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.keycloak_sync import sync_agents_from_keycloak

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()
APP_VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    synced = sync_agents_from_keycloak()
    logger.info("Startup complete; %s eligible advisors synchronized", synced)
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version=APP_VERSION,
    description="Lead collection, qualification, recommendations and sales workflow API.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.public_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001
        logger.exception("Unhandled request error", extra={"request_id": request_id})
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )
    elapsed = time.perf_counter() - start
    response.headers["Server-Timing"] = f"app;dur={elapsed * 1000:.1f}"
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.app_name, "version": APP_VERSION, "docs": "/api/docs"}


app.include_router(api_router)
app.include_router(media_router)
