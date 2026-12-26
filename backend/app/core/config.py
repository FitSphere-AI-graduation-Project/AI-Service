"""FitSphere AI-Service — application settings (environment-driven)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# repo root: .../AI-Service/backend/app/core/config.py -> parents[3] = AI-Service
_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_ENV = _REPO_ROOT / ".env"


class Settings(BaseSettings):
    """All runtime configuration. Values come from .env or environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(_DEFAULT_ENV) if _DEFAULT_ENV.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- service ---
    ai_env: str = "dev"  # dev | production
    ai_host: str = "0.0.0.0"
    ai_port: int = 8000
    ai_version: str = "1.0.0"
    ai_cors_origins: str = "*"

    # --- security ---
    ai_internal_key: str = "dev-key-change-me"

    # --- model / device ---
    ai_model: str = "auto"  # auto | idm_vton | catvton | stub
    ai_device: str = "auto"  # auto | cuda | cpu
    ai_steps: int = 30
    ai_guidance: float = 2.0
    ai_width: int = 768
    ai_height: int = 1024
    ai_queue_max: int = 4
    ai_scene_timeout_ms: int = 120_000
    ai_queue_timeout_ms: int = 30_000

    # --- hugging face cache ---
    hf_home: str = "D:/ai-models/hf"
    hf_hub_cache: str = "D:/ai-models/hf/hub"

    # --- privacy ---
    ai_retain_hours: int = 24
    ai_max_body_mb: int = 12

    # --- rate limit ---
    ai_rate_limit_per_min: int = 4

    # --- logging ---
    ai_log_level: str = "INFO"

    # --------------------------------------------------------------
    # derived values
    # --------------------------------------------------------------
    @property
    def cors_origins(self) -> list[str]:
        raw = self.ai_cors_origins.strip()
        if raw in ("", "*"):
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def outputs_dir(self) -> Path:
        return _REPO_ROOT / "outputs"

    @property
    def samples_dir(self) -> Path:
        return _REPO_ROOT / "samples"

    @property
    def is_production(self) -> bool:
        return self.ai_env.lower() == "production"

    def export_hf_env(self) -> None:
        """Make sure Hugging Face libraries write to the configured cache."""
        os.environ.setdefault("HF_HOME", self.hf_home)
        os.environ.setdefault("HF_HUB_CACHE", self.hf_hub_cache)


@lru_cache
def get_settings() -> Settings:
    return Settings()
