#!/usr/bin/env python
"""Download model weights into the configured Hugging Face cache (docs/02 §3).

Usage (from backend/):
    python scripts/download_model.py --model idm-vton
    python scripts/download_model.py --model catvton
    python scripts/download_model.py --model pose-lite      # MediaPipe pose model
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

# make `app` importable when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402

MODELS = {
    "idm-vton": "yisol/IDM-VTON",
    "catvton": "zhengchong/CatVTON",
    "sd-xl": "stabilityai/stable-diffusion-xl-base-1.0",
}

POSE_LITE_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/"
    "pose_landmarker_lite.task"
)


def _check_disk(target: Path, need_gb: float = 20.0) -> None:
    """Refuse to fill a nearly-full drive with weights (docs/04 §3)."""
    target.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(target).free / (1024 ** 3)
    drive = target.drive or str(target)
    print(f"target: {target}  free: {free_gb:.1f} GB")
    if drive.upper().startswith("C") and free_gb < need_gb:
        raise SystemExit(
            f"Refusing to download into {target}: only {free_gb:.1f} GB free on C:. "
            "Set HF_HOME / HF_HUB_CACHE to D:/ai-models/... first."
        )


def download_hf(model_key: str) -> None:
    from huggingface_hub import snapshot_download

    settings = get_settings()
    settings.export_hf_env()
    cache = Path(settings.hf_hub_cache)
    _check_disk(cache)
    repo = MODELS[model_key]
    print(f"downloading {repo} -> {cache}")
    path = snapshot_download(repo_id=repo, cache_dir=str(cache))
    print(f"done: {path}")


def download_pose_lite() -> None:
    import urllib.request

    dest = Path(__file__).resolve().parents[2] / "frontend" / "public" / "models" / "pose_landmarker_lite.task"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print(f"already present: {dest}")
        return
    print(f"fetching {POSE_LITE_URL}")
    urllib.request.urlretrieve(POSE_LITE_URL, dest)
    print(f"done: {dest} ({dest.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download FitSphere AI-Service model weights")
    parser.add_argument("--model", required=True, choices=["idm-vton", "catvton", "sd-xl", "pose-lite"])
    args = parser.parse_args()
    if args.model == "pose-lite":
        download_pose_lite()
    else:
        download_hf(args.model)


if __name__ == "__main__":
    main()
