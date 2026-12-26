"""Garment preparation: isolate the garment, clean alpha, normalise size.

See docs/07_Garment_Preparation.md. The heavy background-removal libraries
(rembg / onnxruntime) are optional: when they are not installed the pipeline
falls back to a chroma-key (single-colour background) and then to a
"use-as-is" acceptance if the image already has an alpha channel.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

from app.core.errors import ServiceError

# quality gates (docs/07 §3.3)
MIN_COVERAGE = 0.08
MAX_COVERAGE = 0.85


@dataclass
class GarmentAsset:
    image: Image.Image  # RGBA, 768x1024 letterboxed
    coverage: float
    sha256: str | None = None


def _has_real_alpha(img: Image.Image) -> bool:
    """True when the image has an alpha channel with non-trivial transparency."""
    if img.mode != "RGBA":
        return False
    alpha = np.asarray(img.getchannel("A"))
    # at least 5 % transparent pixels and at least 5 % opaque pixels
    transparent = (alpha < 16).mean()
    opaque = (alpha > 240).mean()
    return transparent > 0.05 and opaque > 0.05


def _border_is_uniform(img: Image.Image, threshold: float = 8.0) -> bool:
    """True when the image border is one flat colour (chroma-key candidate)."""
    rgb = np.asarray(img.convert("RGB")).astype(np.float32)
    border = np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]])
    return float(border.std(axis=0).mean()) < threshold


def chroma_key(img: Image.Image, tolerance: float = 30.0) -> Image.Image:
    """Remove a uniform background by flood-fill from the border colours."""
    rgb = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w, _ = rgb.shape
    corners = np.array([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]])
    key = corners.mean(axis=0)
    dist = np.sqrt(((rgb - key) ** 2).sum(axis=2))
    background = dist < tolerance

    # keep only background connected to the border: flood from the outside
    visited = np.zeros((h, w), dtype=bool)
    stack = [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]
    while stack:
        y, x = stack.pop()
        if y < 0 or y >= h or x < 0 or x >= w or visited[y, x] or not background[y, x]:
            continue
        visited[y, x] = True
        stack.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))

    rgba = np.dstack([rgb.astype(np.uint8), np.where(visited, 0, 255).astype(np.uint8)])
    return Image.fromarray(rgba, mode="RGBA")


def remove_background(img: Image.Image) -> Image.Image:
    """Run rembg when available; else chroma-key; else return as-is."""
    if _has_real_alpha(img):
        return img.convert("RGBA")

    try:  # optional dependency: rembg + onnxruntime
        from rembg import remove  # type: ignore

        out = remove(img)
        return out.convert("RGBA")
    except Exception:
        pass

    if _border_is_uniform(img):
        return chroma_key(img)

    return img.convert("RGBA")


def _clean_alpha(img: Image.Image) -> Image.Image:
    """Drop tiny islands, close pinholes, feather the edge."""
    alpha = np.asarray(img.getchannel("A"))
    mask = (alpha > 32).astype(np.uint8) * 255
    if mask.any():
        ys, xs = np.nonzero(mask)
        # bounding box (no islands handling needed in the simple path)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        if (x1 - x0) * (y1 - y0) < 0.02 * img.width * img.height:
            return img  # tiny speck; let the gate reject it
    mask_img = Image.fromarray(mask, mode="L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    mask_img = mask_img.filter(ImageFilter.GaussianBlur(0.8))
    out = img.copy()
    out.putalpha(mask_img)
    return out


def _crop_to_foreground(img: Image.Image, pad: float = 0.05) -> Image.Image:
    alpha = np.asarray(img.getchannel("A"))
    ys, xs = np.nonzero(alpha > 16)
    if len(xs) == 0:
        return img
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    px = int((x1 - x0) * pad)
    py = int((y1 - y0) * pad)
    box = (max(0, x0 - px), max(0, y0 - py), min(img.width, x1 + px), min(img.height, y1 + py))
    return img.crop(box)


def _bounds_touch_edge(img: Image.Image) -> bool:
    """True when the opaque bbox touches the frame border (garment is cut off)."""
    alpha = np.asarray(img.getchannel("A"))
    ys, xs = np.nonzero(alpha > 16)
    if len(xs) == 0:
        return False
    return xs.min() == 0 or ys.min() == 0 or xs.max() == img.width - 1 or ys.max() == img.height - 1


def prepare_garment(img: Image.Image, *, target=(768, 1024), strict: bool = True) -> GarmentAsset:
    """Full garment pipeline from docs/07 §3. Raises ServiceError on gate failure."""
    rgba = remove_background(img)
    rgba = _clean_alpha(rgba)

    alpha = np.asarray(rgba.getchannel("A"))
    coverage = float((alpha > 32).mean())

    if strict:
        if coverage < MIN_COVERAGE:
            raise ServiceError("garment_not_isolated", "garment foreground is too small or missing")
        if coverage > MAX_COVERAGE:
            raise ServiceError("garment_coverage_out_of_range", "garment fills too much of the frame")
        if _bounds_touch_edge(rgba):
            raise ServiceError("garment_touching_border", "garment is cut off by the frame")
        foreground = np.asarray(rgba.convert("RGB"))[alpha > 32]
        if foreground.size and float(foreground.std()) < 10:
            raise ServiceError("garment_blank", "garment looks blank")

    cropped = _crop_to_foreground(rgba)

    # letterbox to the model size
    tw, th = target
    cropped.thumbnail((tw, th), Image.LANCZOS)
    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    canvas.paste(cropped, ((tw - cropped.width) // 2, (th - cropped.height) // 2), cropped)
    return GarmentAsset(image=canvas, coverage=coverage)
