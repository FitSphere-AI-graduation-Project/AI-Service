"""Privacy guarantees (docs/11): logs never contain payloads; no files written."""
from __future__ import annotations

import logging

from tests.conftest import KEY

SENTINEL = "U0VOVElORUxQQVlMT0FE" * 8  # looks like a base64 image body


def test_logs_never_contain_payload(client, caplog, person_b64, garment_b64):
    with caplog.at_level(logging.DEBUG):
        r = client.post("/api/v1/tryon", headers=KEY, json={
            "person_image_b64": SENTINEL, "garment_image_b64": SENTINEL, "category": "upper"})
    assert r.status_code == 200
    # let the worker finish the (failed) job so its log line is emitted too
    import time
    job_id = r.json()["job_id"]
    for _ in range(100):
        j = client.get(f"/api/v1/jobs/{job_id}", headers=KEY).json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    for rec in caplog.records:
        assert SENTINEL not in rec.getMessage()


def test_retain_false_writes_no_files(client, person_b64, garment_b64, tmp_path):
    import time

    from app.core.config import get_settings

    outputs = get_settings().outputs_dir
    before = set(outputs.rglob("*")) if outputs.exists() else set()
    r = client.post("/api/v1/tryon", headers=KEY, json={
        "person_image_b64": person_b64, "garment_image_b64": garment_b64,
        "category": "upper", "retain": False})
    job_id = r.json()["job_id"]
    for _ in range(100):
        j = client.get(f"/api/v1/jobs/{job_id}", headers=KEY).json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(0.1)
    after = set(outputs.rglob("*")) if outputs.exists() else set()
    assert after == before
    assert j["privacy"]["stored_files"] == 0
