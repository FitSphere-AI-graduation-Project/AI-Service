# 16 · Roadmap

> Phased delivery. Each phase is independently demoable and mapped to the project plan and risk register.
>
> **The full, file-level task list (96 tasks, IDs, owners, DoD) is in [`19_Task_Breakdown.md`](19_Task_Breakdown.md).** This page is the bird's-eye view; that page is the checklist you actually tick.

---

## Phase overview

| Phase | Theme | Outcome |
|---|---|---|
| **P0** | Scaffolding | repo, docs, CI, stub service, `/health` |
| **P1** | AR Live MVP | camera try-on with pose overlay (FR-6, NFR-2) |
| **P2** | Photo Try-On | IDM-VTON on T4 via job API (FR-6, NFR-3) |
| **P3** | Size + Recommendations | size engine, recommender, analytics (FR-3, FR-8, FR-17) |
| **P4** | Reaction + polish | facial reaction (FR-7), segmentation occlusions, tuning |
| **P5** | Integration hardening | .NET wiring end-to-end, load test, thesis numbers |

---

## P0 — Scaffolding (start now)

- [ ] repo created, README + docs index
- [ ] `backend/app/main.py` with `/api/v1/health`
- [ ] settings + `.env.example`
- [ ] stub model so the whole API works without weights
- [ ] CI workflow (lint + tests)
- [ ] `samples/` fixtures

**Exit:** `uvicorn app.main:app` → `/docs` shows health; CI green.

---

## P1 — AR Live MVP

- [ ] `pose_estimator.ts` with BlazePose lite (WASM)
- [ ] One-Euro filter
- [ ] shoulders/hips anchors → garment quad
- [ ] WebGL homography warp + alpha compositing
- [ ] controls: size, colour, mirror, capture
- [ ] failure UX (permission, no person, no camera)
- [ ] fps + first-frame instrumentation

**Exit:** acceptance checklist §AR green on 2 laptops; first frame ≤ 3 s; ≥ 25 fps.

**Risk link:** R03 (device compatibility), R10 (speed).

---

## P2 — Photo Try-On

- [ ] job queue + job store (TTL)
- [ ] IDM-VTON wrapper + model loader (VRAM policy)
- [ ] CatVTON fallback
- [ ] garment preprocess (rembg)
- [ ] validation codes
- [ ] Kaggle notebook + cloudflared runbook tested
- [ ] React `PhotoTryOn.tsx` with progress + before/after

**Exit:** T4 p95 ≤ 8 s; acceptance checklist §Photo green; runbook reproduced by a teammate.

**Risk link:** R10 (performance), R15 (schedule — integration early).

---

## P3 — Size + Recommendations + Analytics

- [ ] size engine + tests + 30-case manual set
- [ ] recommender (content-based + reaction re-rank) + tests
- [ ] outfit pairing
- [ ] analytics aggregation + group-buy suggestions
- [ ] `events` + `catalog/snapshot` endpoints
- [ ] OpenAPI spec committed, CI diff

**Exit:** size agreement ≥ 80 %; recommend hit-rate@5 ≥ 0.45 on synthetic; analyze budget met.

**Risk link:** R01 (size accuracy), R02 (incomplete product data).

---

## P4 — Reaction + polish

- [ ] FaceLandmarker WASM + blendshape scorer
- [ ] EMA + hysteresis + aggregator
- [ ] opt-in toggle UI
- [ ] reaction → recommendation feedback loop end-to-end
- [ ] selfie segmentation for arm occlusion (AR phase 3)
- [ ] sitting mode refinement
- [ ] mobile browser testing (Android Chrome, iOS Safari)

**Exit:** reaction agreement ≥ 75 % on 5×3 clips; checklist §Reaction green.

**Risk link:** R04 (unrealistic garments), R05 (privacy).

---

## P5 — Integration hardening

- [ ] .NET `AiClient` (C#) calls all endpoints
- [ ] end-to-end demo: product page → Live Try-On → Photo Try-On → save → reaction → recommendation updates
- [ ] load test (20 concurrent jobs), queue behaviour
- [ ] final benchmark table for the thesis
- [ ] docs frozen for submission

**Exit:** defence demo runs without manual intervention; all budgets recorded.

---

## What is explicitly NOT in the roadmap (v1)

- training a VTON model from scratch,
- real-time video diffusion in the browser (needs GPU the client doesn't have),
- accessories (hats, bags, shoes),
- native mobile apps,
- paid inference providers.

---

## Ownership

| Area | Owner |
|---|---|
| AR client | Abdelrahim + frontend teammate |
| Photo model / Kaggle | Abdelrahim |
| Size / recommendations | Abdelrahim (+ any teammate who wants to pair) |
| Integration with .NET/React | teammate (.NET/React) + Abdelrahim for the contract |
