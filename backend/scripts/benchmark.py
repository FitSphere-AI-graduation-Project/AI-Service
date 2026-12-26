#!/usr/bin/env python
"""Simple latency benchmark for a running AI-Service (docs/13 §4).

Usage:
    python scripts/benchmark.py --url http://localhost:8000 --n 10 --key <internal key>
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import statistics
import sys
import time
import urllib.request

from PIL import Image


def _b64_png(color=(210, 190, 180), size=(768, 1024)) -> str:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _b64_garment() -> str:
    img = Image.new("RGBA", (768, 1024), (0, 0, 0, 0))
    for y in range(150, 900):
        for x in range(120, 648):
            img.putpixel((x, y), (30, 60, 140, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _req(method: str, url: str, key: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("X-Internal-Key", key)
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--key", default="dev-key-change-me")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    health = _req("GET", f"{base}/api/v1/health")
    print("health:", health)

    person, garment = _b64_png(), _b64_garment()
    ack_times: list[float] = []
    end_to_end: list[float] = []

    for i in range(args.n):
        t0 = time.perf_counter()
        ack = _req("POST", f"{base}/api/v1/tryon", args.key, {
            "person_image_b64": person, "garment_image_b64": garment,
            "category": "upper", "options": {"return_b64": False},
        })
        ack_times.append((time.perf_counter() - t0) * 1000)
        job_id = ack["job_id"]
        while True:
            j = _req("GET", f"{base}/api/v1/jobs/{job_id}", args.key)
            if j["status"] in ("done", "failed"):
                break
            time.sleep(0.05)
        end_to_end.append((time.perf_counter() - t0) * 1000)
        print(f"job {i + 1}/{args.n}: {j['status']} in {end_to_end[-1]:.0f} ms")

    def p(arr: list[float], q: float) -> float:
        s = sorted(arr)
        return s[min(len(s) - 1, int(q * len(s)))]

    print("\nack p50/p95 ms:", round(statistics.median(ack_times), 1), round(p(ack_times, 0.95), 1))
    print("end-to-end p50/p95 ms:", round(statistics.median(end_to_end), 1), round(p(end_to_end, 0.95), 1))


if __name__ == "__main__":
    main()
