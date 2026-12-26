"""Image utilities: base64 decode, validation, resizing, hashing."""
from __future__ import annotations

import base64
import binascii
import hashlib
import io

from PIL import Image, ImageOps

from app.core.errors import ServiceError

# decompression-bomb guard (docs/11 §2)
Image.MAX_IMAGE_PIXELS = 40_000_000


def b64_to_bytes(data: str, *, max_bytes: int = 12 * 1024 * 1024) -> bytes:
    """Decode a base64 string (no data-URL prefix) into raw bytes."""
    if data.startswith("data:"):
        # be forgiving: strip the data-URL prefix
        data = data.split(",", 1)[1] if "," in data else data
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ServiceError("invalid_image", "base64 payload is not valid") from exc
    if len(raw) > max_bytes:
        raise ServiceError("payload_too_large", "image exceeds the size limit", status=413)
    if not raw:
        raise ServiceError("invalid_image", "empty image payload")
    return raw


def bytes_to_image(raw: bytes) -> Image.Image:
    """Decode bytes into an RGB PIL image, EXIF-rotated."""
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        img.load()
    except Exception as exc:  # PIL raises many exception types
        raise ServiceError("invalid_image", "bytes are not a decodable image") from exc
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    return img


def to_rgb(img: Image.Image) -> Image.Image:
    if img.mode == "RGB":
        return img
    rgba = img.convert("RGBA")
    background = Image.new("RGB", rgba.size, (255, 255, 255))
    background.paste(rgba, mask=rgba.split()[-1])
    return background


def fit_letterbox(img: Image.Image, width: int, height: int, *, background=(0, 0, 0, 0)) -> Image.Image:
    """Resize keeping aspect, centred on a canvas of width x height."""
    img = img.convert("RGBA")
    img.thumbnail((width, height), Image.LANCZOS)
    canvas = Image.new("RGBA", (width, height), background)
    x = (width - img.width) // 2
    y = (height - img.height) // 2
    canvas.paste(img, (x, y), img)
    return canvas


def image_to_b64(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def image_sha256(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return sha256_hex(buf.getvalue())
