"""FastAPI routes for health and try-on."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Header, Request

from app.api.schemas import HealthResponse, JobStatusResponse, TryOnAccepted, TryOnRequest
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.services.tryon.job_queue import JobStore

router = APIRouter(prefix="/api/v1", tags=["tryon"])

_STARTED_AT = time.time()


def require_internal_key(x_internal_key: str | None = Header(default=None, alias="X-Internal-Key")) -> None:
    """Constant-time check of the shared secret (docs/11 §2)."""
    import hmac

    expected = get_settings().ai_internal_key
    if not x_internal_key or not hmac.compare_digest(x_internal_key, expected):
        raise ServiceError("unauthorized", "missing or invalid X-Internal-Key", status=401)


def get_job_store(request: Request) -> JobStore:
    return request.app.state.job_store


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    from app.services.tryon.model_loader import get_model_loader

    loader = get_model_loader()
    settings = get_settings()
    device = loader.device
    store: JobStore = request.app.state.job_store
    return HealthResponse(
        status="ok" if loader.is_ready else "warming_up",
        version=settings.ai_version,
        device=device.device,
        gpu=device.name,
        vram_total_gb=device.vram_gb,
        models_loaded=loader.loaded_models,
        queue_depth=store.queue_depth,
        uptime_s=int(time.time() - _STARTED_AT),
    )


@router.post("/tryon", response_model=TryOnAccepted, dependencies=[Depends(require_internal_key)])
async def create_tryon(req: TryOnRequest, store: JobStore = Depends(get_job_store)) -> TryOnAccepted:
    if store.queue_depth >= store.max_depth:
        raise ServiceError("queue_full", "too many pending jobs, retry shortly", status=429, retry_after=5)
    job = store.submit(req)
    eta_ms = 5200 if "stub" not in (job.model_used or "") else 10
    return TryOnAccepted(job_id=job.job_id, status="queued", eta_ms=eta_ms, queue_depth=store.queue_depth)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse, dependencies=[Depends(require_internal_key)])
async def get_job(job_id: str, store: JobStore = Depends(get_job_store)) -> JobStatusResponse:
    job = store.get(job_id)
    if job is None:
        raise ServiceError("job_not_found", "unknown or expired job id", status=404)
    return job.to_response()
