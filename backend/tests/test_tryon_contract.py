"""Contract / API integration tests (docs/12)."""
from __future__ import annotations

import time

from tests.conftest import KEY


def test_health_no_auth(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("ok", "warming_up")
    assert "models_loaded" in body


def test_tryon_requires_key(client, person_b64, garment_b64):
    r = client.post("/api/v1/tryon", json={
        "person_image_b64": person_b64, "garment_image_b64": garment_b64, "category": "upper"})
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "unauthorized"


def test_tryon_job_lifecycle_stub(client, person_b64, garment_b64):
    r = client.post("/api/v1/tryon", headers=KEY, json={
        "person_image_b64": person_b64, "garment_image_b64": garment_b64,
        "category": "upper", "options": {"steps": 10, "seed": 1}})
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    deadline = time.time() + 15
    status = None
    while time.time() < deadline:
        j = client.get(f"/api/v1/jobs/{job_id}", headers=KEY).json()
        status = j["status"]
        if status in ("done", "failed"):
            break
        time.sleep(0.1)
    assert status == "done", j
    assert j["result_image_b64"]
    assert j["privacy"]["retained"] is False
    assert j["model_used"] is not None


def test_job_not_found(client):
    r = client.get("/api/v1/jobs/tr_does_not_exist", headers=KEY)
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "job_not_found"


def test_person_too_small(client, garment_b64):
    from tests.conftest import _png_b64

    small = client.post("/api/v1/tryon", headers=KEY, json={
        "person_image_b64": _png_b64(size=(200, 300)),
        "garment_image_b64": garment_b64, "category": "upper"})
    assert small.status_code == 200
    # the job fails asynchronously with person_too_small
    job_id = small.json()["job_id"]
    for _ in range(100):
        j = client.get(f"/api/v1/jobs/{job_id}", headers=KEY).json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert j["status"] == "failed"
    assert j["error"]["code"] == "person_too_small"
