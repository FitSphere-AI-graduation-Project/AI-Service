"""Try-on service: validation → garment prep → model inference → result.

The handler runs inside the JobStore worker (single job at a time).
Heavy model code is wrapped so the rest of the API works without torch.
"""
from __future__ import annotations

import asyncio
import logging
import time

from PIL import Image

from app.api.schemas import TryOnRequest
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.services.garment.preprocess import prepare_garment
from app.services.tryon.job_queue import Job
from app.services.tryon.model_loader import get_model_loader
from app.utils import images as im

log = logging.getLogger("ai.tryon")

CATEGORY_PROMPTS = {
    "upper": "a photo of a person wearing the upper garment",
    "lower": "a photo of a person wearing the lower garment",
    "full": "a photo of a person wearing the full outfit",
}
NEGATIVE_PROMPT = "monochrome, lowres, bad anatomy, worst quality, low quality"


def _decode_inputs(req: TryOnRequest) -> tuple[Image.Image, Image.Image]:
    settings = get_settings()
    max_bytes = settings.ai_max_body_mb * 1024 * 1024
    person_raw = im.b64_to_bytes(req.person_image_b64, max_bytes=max_bytes)
    garment_raw = im.b64_to_bytes(req.garment_image_b64, max_bytes=max_bytes)
    person = im.bytes_to_image(person_raw)
    garment = im.bytes_to_image(garment_raw)

    if min(person.size) < 512:
        raise ServiceError("person_too_small", "person photo shorter side must be at least 512 px")
    return person, garment


def _run_stub(person: Image.Image, garment: Image.Image, job: Job) -> Image.Image:
    """Deterministic placeholder used in CI / CPU dev (no weights)."""
    canvas = person.convert("RGBA").copy()
    g = garment.convert("RGBA")
    g.thumbnail((canvas.width // 2, canvas.height // 2))
    canvas.paste(g, (canvas.width // 2 - g.width // 2, canvas.height // 4), g)
    return canvas.convert("RGB")


def _run_pipe(pipe, person: Image.Image, garment: Image.Image, job: Job) -> Image.Image:
    """Call the loaded diffusers pipeline with the IDM-VTON parameter set."""
    settings = get_settings()
    opts = job.request.options
    result = pipe(
        prompt=CATEGORY_PROMPTS[job.request.category],
        negative_prompt=NEGATIVE_PROMPT,
        image=person,
        mask_image=Image.new("L", person.size, 255),
        garment_image=garment.convert("RGB"),
        num_inference_steps=opts.steps,
        guidance_scale=settings.ai_guidance,
        width=settings.ai_width,
        height=settings.ai_height,
        generator=None,
    )
    return result.images[0]


async def handle_tryon_job(job: Job) -> None:
    """The worker handler. Mutates `job` with progress/result."""
    loader = get_model_loader()
    started = time.perf_counter()

    job.stage = "preparing"
    job.progress = 0.1
    person, raw_garment = await asyncio.to_thread(_decode_inputs, job.request)

    job.stage = "preparing_garment"
    job.progress = 0.2
    asset = await asyncio.to_thread(prepare_garment, raw_garment)
    job.progress = 0.3

    job.stage = "diffusion"
    job.progress = 0.4
    job.model_used = loader.model_name
    job.device = loader.device.device

    if loader.pipe is None:
        result = await asyncio.to_thread(_run_stub, person, asset.image, job)
    else:
        result = await asyncio.to_thread(_run_pipe, loader.pipe, person, asset.image, job)

    job.stage = "postprocess"
    job.progress = 0.9
    if job.request.options.return_b64:
        job.result_image_b64 = await asyncio.to_thread(im.image_to_b64, result, "PNG")
    job.inference_time_ms = int((time.perf_counter() - started) * 1000)
    job.retained = bool(job.request.retain)
    log.info("tryon.done", extra={"job_id": job.job_id, "model": job.model_used,
                                  "device": job.device, "inference_time_ms": job.inference_time_ms,
                                  "person_sha256": im.image_sha256(person)[:12], "retained": job.retained})
