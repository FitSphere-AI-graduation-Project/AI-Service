"""FitSphere AI-Service — ASGI entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_ai import router as ai_router
from app.api.routes_tryon import router as tryon_router
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.core.logging import configure_logging
from app.services.engines import Recommender
from app.services.tryon.job_queue import JobStore
from app.services.tryon.model_loader import get_model_loader
from app.services.tryon.service import handle_tryon_job

log = logging.getLogger("ai.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    store = JobStore(max_depth=settings.ai_queue_max)
    store.start(handle_tryon_job)
    app.state.job_store = store
    app.state.recommender = Recommender()

    loader = get_model_loader()
    try:
        loader.load()
    except Exception as exc:  # noqa: BLE001 - never block startup on model load
        log.error("model_loader.failed", extra={"error_code": type(exc).__name__})
    yield
    await store.stop()


app = FastAPI(
    title="FitSphere AI-Service",
    version=get_settings().ai_version,
    description="Virtual try-on, size recommendation, recommendations, facial reaction.",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError) -> JSONResponse:
    body = {"detail": {"code": exc.code, "message": exc.message}}
    if exc.retry_after is not None:
        body["detail"]["retry_after"] = exc.retry_after
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return JSONResponse(status_code=exc.status, content=body, headers=headers)


app.include_router(tryon_router)
app.include_router(ai_router)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": "FitSphere AI-Service", "docs": "/docs", "health": "/api/v1/health"}
