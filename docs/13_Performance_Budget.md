# 13 · Performance Budget

> NFR-7 says *"The system should respond to user actions within 3 seconds."*
> This document says exactly how each AI path meets or intentionally bends that, and how we measure it.

---

## 1. Budgets per path

| Path | First response | Full result | p95 target | How it's met |
|---|---|---|---|---|
| **AR Live — camera start** | — | ≤ 1.5 s | 1.5 s | `getUserMedia`, WASM model preloaded at page load |
| **AR Live — first overlay frame** | ≤ 3 s | — | 3 s | pose lite model + first inference ≈ 1.2 s on mid laptop |
| **AR Live — steady state** | — | 30 fps | ≥ 25 fps | frame budget 33 ms (§3) |
| **Photo Try-On — API ack** | ≤ 250 ms | — | 250 ms | async job: validate + enqueue only |
| **Photo Try-On — T4** | — | 3–6 s | 8 s | fp16, attention slicing, batch 1 |
| **Photo Try-On — RTX 2060 6 GB** | — | 90–150 s | 150 s | CatVTON, vae slicing, 1 concurrent job |
| **Size recommend** | — | < 50 ms | 50 ms | pure Python, O(rows×channels) |
| **Recommend** | — | < 80 ms | 80 ms | numpy cosine over ≤ 500 candidates |
| **Analyze (100k events)** | — | < 300 ms | 300 ms | single pass aggregation |
| **Health** | — | < 10 ms | — | cached |

> The 3 s NFR is satisfied by the **AR path** (the default user action "turn on try-on"). The **Photo path** is explicitly documented as a higher-latency, higher-quality mode; the job API keeps the *response* under 250 ms so the UI never blocks.

---

## 2. Where the time goes (T4, IDM-VTON, 768×1024, 30 steps)

| Stage | ms |
|---|---|
| request parse + validate | 15 |
| garment preprocess (cached asset: 0; on-the-fly rembg ≈ 400) | 0–400 |
| text encode | 40 |
| diffusion 30 steps | 2 800 – 4 500 |
| VAE decode | 300 |
| PNG encode + base64 | 150 |
| **total** | **≈ 3.3 – 5.4 s** |

On RTX 2060 6 GB (CatVTON ~20 steps): diffusion dominates at ~90–140 s; preprocess and decode are negligible.

---

## 3. Client frame budget (33 ms @ 30 fps)

| Stage | budget | notes |
|---|---|---|
| `requestVideoFrameCallback` wait | 16.7 | tied to display |
| BlazePose lite WASM (CPU) | 8–14 | biggest item; off main thread |
| One-Euro filter (≈ 20 landmarks) | < 0.1 | trivial |
| homography mesh build (2×8 grid) | < 0.3 | |
| WebGL warp + composite | 1–2 | 1 draw call |
| **headroom** | ~15 ms | allows 2× slower machines |

If the fps counter drops below 15 for 3 s → switch to 20 fps target and lower `devicePixelRatio` to 1.

---

## 4. Measurement methodology

- **Server**: `backend/scripts/benchmark.py` — posts N requests to a running service, records `inference_time_ms` returned by the job + wall-clock; prints p50/p95.
- **Client**: `frontend/src/overlay/useTryOn.ts` keeps a rolling fps + first-frame timestamp; dev overlay shows them (hidden in production).
- **CI**: `tests/perf/test_budgets.py` runs size/recommend/analyze budgets with `pytest-benchmark`-style asserts (no GPU required). GPU numbers are recorded in the thesis table manually from benchmark runs and committed to `docs/benchmarks/` (optional).

### Reference results (to be filled after the first T4 run)

| Date | Device | Model | p50 | p95 | Notes |
|---|---|---|---|---|---|
| — | Tesla T4 | IDM-VTON | — | — | first run pending |
| — | RTX 2060 6 GB | CatVTON | — | — | first run pending |

---

## 5. Mitigations if a budget is missed

| Symptom | Tuning knob |
|---|---|
| Photo too slow on T4 | `AI_STEPS=20`, `AI_RES=768x1024` (not lower — quality drops visibly) |
| Photo too slow on RTX 2060 | use CatVTON; never run IDM-VTON on 6 GB |
| AR fps low | BlazePose **lite** model; frame skip; canvas DPR 1 |
| AR overlay lags behind hand motion | raise `fc_min` (less smoothing, more responsive) — One-Euro in `config/tryon.ts` |
| First frame slow on mobile | preload WASM + model at page load (`<link rel=preload>`) |
| API ack slow | ack is only validation + enqueue; if > 250 ms, check base64 decode (stream it) |

---

## 6. SLA for the integration

- .NET backend timeout on `POST /api/v1/tryon`: **5 s** (ack only).
- Poll timeout: **180 s** (covers RTX 2060 worst case).
- Poll interval: 1 s → backoff 2 s → 3 s.
- If `AI_SERVICE_URL` is unreachable, the platform must degrade to **Live AR only** with a banner; the rest of the shop keeps working (risk R10 mitigation).
