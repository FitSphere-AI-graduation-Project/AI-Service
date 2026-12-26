"""Garment prep tests (docs/07)."""
import pytest
from PIL import Image

from app.core.errors import ServiceError
from app.services.garment.preprocess import prepare_garment


def _shirt_on_transparent() -> Image.Image:
    img = Image.new("RGBA", (800, 1000), (0, 0, 0, 0))
    for y in range(200, 850):
        for x in range(150, 650):
            img.putpixel((x, y), (40, 80, 160, 255))
    return img


def test_existing_alpha_is_kept_and_resized():
    asset = prepare_garment(_shirt_on_transparent())
    assert asset.image.size == (768, 1024)
    assert asset.coverage > 0.3


def test_chroma_key_removes_uniform_background():
    img = Image.new("RGB", (800, 1000), (255, 255, 255))
    for y in range(200, 850):
        for x in range(150, 650):
            img.putpixel((x, y), (40, 80, 160))
    asset = prepare_garment(img)
    assert asset.image.size == (768, 1024)
    assert 0.2 < asset.coverage < 0.6


def test_blank_image_is_rejected():
    with pytest.raises(ServiceError) as exc:
        prepare_garment(Image.new("RGBA", (800, 1000), (0, 0, 0, 0)))
    assert exc.value.code in ("garment_not_isolated", "garment_blank")


def test_garment_touching_border_is_rejected():
    img = Image.new("RGBA", (800, 1000), (0, 0, 0, 0))
    for y in range(0, 900):
        for x in range(0, 500):
            img.putpixel((x, y), (40, 80, 160, 255))
    with pytest.raises(ServiceError) as exc:
        prepare_garment(img)
    assert exc.value.code == "garment_touching_border"
