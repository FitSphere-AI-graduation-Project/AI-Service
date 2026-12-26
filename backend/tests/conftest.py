import base64
import io
import os

import pytest
from fastapi.testclient import TestClient
from PIL import Image

os.environ.setdefault("AI_MODEL", "stub")
os.environ.setdefault("AI_INTERNAL_KEY", "test-key")
os.environ.setdefault("AI_DEVICE", "cpu")

from app.main import app  # noqa: E402

KEY = {"X-Internal-Key": "test-key"}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _png_b64(color=(220, 200, 190), size=(768, 1024), mode="RGB") -> str:
    img = Image.new(mode, size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _garment_b64() -> str:
    """A garment with a transparent background and an opaque centre."""
    img = Image.new("RGBA", (768, 1024), (0, 0, 0, 0))
    for y in range(150, 900):
        for x in range(120, 648):
            img.putpixel((x, y), (30, 60, 140, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


@pytest.fixture
def person_b64():
    return _png_b64()


@pytest.fixture
def garment_b64():
    return _garment_b64()
