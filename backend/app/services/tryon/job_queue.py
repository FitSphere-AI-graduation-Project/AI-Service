"""In-process async job queue with TTL (docs/06 §3-4).

A job is a small state machine: queued -> running -> done | failed.
The worker is a single asyncio task (one GPU job at a time).
"""
from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field

from app.api.schemas import JobError, JobStatusResponse, PrivacyInfo, TryOnRequest

JOB_TTL_SECONDS = 600  # 10 minutes


@dataclass
class Job:
    job_id: str
    request: TryOnRequest
    status: str = "queued"          # queued | running | done | failed
    progress: float = 0.0
    stage: str = "queued"
    result_image_b64: str | None = None
    inference_time_ms: int | None = None
    model_used: str | None = None
    device: str | None = None
    retained: bool = False
    error: JobError | None = None
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None

    def to_response(self) -> JobStatusResponse:
        return JobStatusResponse(
            job_id=self.job_id,
            status=self.status,  # type: ignore[arg-type]
            progress=self.progress,
            stage=self.stage,
            result_image_b64=self.result_image_b64,
            inference_time_ms=self.inference_time_ms,
            model_used=self.model_used,
            device=self.device,
            privacy=PrivacyInfo(retained=self.retained, stored_files=0) if self.status in ("done", "failed") else None,
            error=self.error,
        )


def new_job_id() -> str:
    return "tr_" + uuid.uuid4().hex[:24]


class JobStore:
    def __init__(self, max_depth: int = 4, ttl: int = JOB_TTL_SECONDS) -> None:
        self._jobs: dict[str, Job] = {}
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self.max_depth = max_depth
        self.ttl = ttl
        self._worker_task: asyncio.Task | None = None

    # ------------------------------------------------------------ lifecycle
    def start(self, handler) -> None:
        """Start the worker; `handler(job)` is an async callable doing the inference."""
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker(handler))

    async def stop(self) -> None:
        if self._worker_task is not None:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except (asyncio.CancelledError, Exception):
                pass
            self._worker_task = None

    async def _worker(self, handler) -> None:
        while True:
            job_id = await self._queue.get()
            job = self._jobs.get(job_id)
            if job is None or job.status != "queued":
                continue
            job.status = "running"
            job.stage = "starting"
            job.progress = 0.05
            try:
                await handler(job)
                job.status = "done"
                job.stage = "finished"
                job.progress = 1.0
                job.finished_at = time.time()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - job failure must not kill the worker
                code = getattr(exc, "code", None) or "inference_failed"
                retry = getattr(exc, "retry_after", None)
                status = getattr(exc, "status", 500)
                if isinstance(exc, asyncio.TimeoutError):
                    code, status = "timeout", 504
                job.status = "failed"
                job.stage = "failed"
                job.error = JobError(code=str(code), message=str(exc)[:500], retry_after=retry)
                job.finished_at = time.time()
                job._http_status = status  # type: ignore[attr-defined]

    # ------------------------------------------------------------ api
    @property
    def queue_depth(self) -> int:
        return self._queue.qsize()

    def submit(self, request: TryOnRequest) -> Job:
        self._gc()
        job = Job(job_id=new_job_id(), request=request)
        self._jobs[job.job_id] = job
        self._queue.put_nowait(job.job_id)
        return job

    def get(self, job_id: str) -> Job | None:
        self._gc()
        return self._jobs.get(job_id)

    def _gc(self) -> None:
        now = time.time()
        expired = [jid for jid, j in self._jobs.items()
                   if j.finished_at is not None and now - j.finished_at > self.ttl]
        for jid in expired:
            self._jobs.pop(jid, None)
