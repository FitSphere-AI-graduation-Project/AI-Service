"""Model loader + VRAM policy (docs/02 §5).

Loads the try-on model once per process. The heavy libraries (torch,
diffusers) are imported lazily so the service starts on a CPU-only laptop
and CI can run with AI_MODEL=stub.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.core.config import Settings, get_settings

log = logging.getLogger("ai.models")


@dataclass
class DeviceInfo:
    device: str          # "cuda" | "cpu"
    name: str | None     # "Tesla T4"
    vram_gb: float | None


def detect_device(settings: Settings) -> DeviceInfo:
    """Pick the device using the configured policy."""
    if settings.ai_device == "cpu":
        return DeviceInfo("cpu", None, None)
    try:
        import torch  # local import: optional dependency

        if torch.cuda.is_available():
            name = torch.cuda.get_device_name(0)
            vram = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            return DeviceInfo("cuda", name, round(vram, 1))
    except Exception:  # torch missing or CUDA unavailable
        pass
    return DeviceInfo("cpu", None, None)


def choose_model(settings: Settings, device: DeviceInfo) -> str:
    """auto -> idm_vton on >= 14 GB VRAM, catvton on 6-13 GB, stub on CPU (unless forced)."""
    if settings.ai_model != "auto":
        return settings.ai_model
    if device.device == "cpu":
        return "cpu_stub"
    if device.vram_gb is not None and device.vram_gb >= 14:
        return "idm_vton"
    if device.vram_gb is not None and device.vram_gb >= 5.5:
        return "catvton"
    return "cpu_stub"


class ModelLoader:
    """Singleton holder for the active try-on pipeline."""

    def __init__(self) -> None:
        self._pipe = None
        self._model_name: str = "none"
        self._device: DeviceInfo | None = None
        self._loaded_at: float = 0.0

    # ------------------------------------------------------------ state
    @property
    def loaded_models(self) -> list[str]:
        return [self._model_name] if self._pipe is not None and self._model_name not in ("none", "stub") else (
            [self._model_name] if self._model_name == "stub" else [])

    @property
    def device(self) -> DeviceInfo:
        return self._device or detect_device(get_settings())

    @property
    def is_ready(self) -> bool:
        return self._pipe is not None or self._model_name == "stub"

    @property
    def model_name(self) -> str:
        return self._model_name

    # ------------------------------------------------------------ load
    def load(self) -> None:
        settings = get_settings()
        self._device = detect_device(settings)
        name = choose_model(settings, self._device)
        self._model_name = name

        if name in ("stub", "cpu_stub"):
            self._pipe = None
            self._loaded_at = time.time()
            log.info("model_loader.loaded_stub", extra={"model": name, "device": "cpu"})
            return

        settings.export_hf_env()
        if name == "idm_vton":
            self._load_idm_vton(settings)
        elif name == "catvton":
            self._load_catvton(settings)
        self._loaded_at = time.time()

    def _load_idm_vton(self, settings: Settings) -> None:
        import torch
        from diffusers import StableDiffusionPipeline  # local import

        pipe = StableDiffusionPipeline.from_pretrained(
            "yisol/IDM-VTON",
            torch_dtype=torch.float16,
            cache_dir=settings.hf_hub_cache,
        )
        pipe = pipe.to("cuda")
        pipe.enable_attention_slicing()
        self._pipe = pipe
        log.info("model_loader.loaded", extra={"model": "idm_vton", "device": "cuda"})

    def _load_catvton(self, settings: Settings) -> None:
        # CatVTON is loaded from the community diffusers pipeline
        import torch
        from diffusers import DiffusionPipeline  # local import

        pipe = DiffusionPipeline.from_pretrained(
            "zhengchong/CatVTON",
            torch_dtype=torch.float16,
            cache_dir=settings.hf_hub_cache,
        )
        pipe = pipe.to("cuda")
        pipe.enable_vae_slicing()
        self._pipe = pipe
        log.info("model_loader.loaded", extra={"model": "catvton", "device": "cuda"})

    def unload(self) -> None:
        self._pipe = None
        self._model_name = "none"
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    # ------------------------------------------------------------ access
    @property
    def pipe(self):
        return self._pipe


_loader: ModelLoader | None = None


def get_model_loader() -> ModelLoader:
    global _loader
    if _loader is None:
        _loader = ModelLoader()
    return _loader
