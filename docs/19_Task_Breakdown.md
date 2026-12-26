# 19 · Task Breakdown (granular)

> Every task that belongs to the AI part, down to file level. Each task has an **ID**, **owner**, **depends on**, **definition of done (DoD)** and the **doc section** it comes from. Tick the box when DoD is met and the PR is merged.
>
> Convention: `T<phase>.<n>` — e.g. `T1.04`. Phases follow [`16_Roadmap.md`](16_Roadmap.md).
> Status: ✅ done in the repo · 🟣 partially done · ⬜ not started.

---

## Summary

| Phase | Tasks | Done | Remaining |
|---|---|---|---|
| P0 Scaffolding | 14 | 14 | 0 |
| P1 AR Live MVP | 18 | 17 | 1 |
| P2 Photo Try-On | 20 | 11 | 9 |
| P3 Size + Recs + Analytics | 19 | 13 | 6 |
| P4 Reaction + polish | 14 | 5 | 9 |
| P5 Integration hardening | 11 | 0 | 11 |
| **Total** | **96** | **60** | **36** |

---

## P0 — Scaffolding & contracts

| ID | Task | Status | Owner | DoD |
|---|---|---|---|---|
| T0.01 | Create GitHub repo `FitSphere-AI-graduation-Project/AI-Service` (public, `main`) | ✅ | Abdelrahim | repo exists, branch protection off for now |
| T0.02 | Root `README.md` (what / layout / quick start / contract / privacy / docs index / team) | ✅ | Abdelrahim | renders on GitHub, links resolve |
| T0.03 | 19 docs in `docs/00…18` + glossary | ✅ | Abdelrahim | each doc has a scope header and no TODO placeholders |
| T0.04 | FastAPI app skeleton + lifespan + CORS + `ServiceError` handler | ✅ | Abdelrahim | `uvicorn app.main:app` serves `/docs` |
| T0.05 | `Settings` (pydantic-settings) + `.env.example` with every key | ✅ | Abdelrahim | every env var used in code appears in `.env.example` |
| T0.06 | Stub model so the API works with no weights (`AI_MODEL=stub`) | ✅ | Abdelrahim | `POST /tryon` → `done` with a synthetic image on CPU |
| T0.07 | JSON logging, payload-free whitelist formatter | ✅ | Abdelrahim | test asserts base64 never appears in a log record |
| T0.08 | `X-Internal-Key` constant-time auth on all non-health routes | ✅ | Abdelrahim | 401 `unauthorized` without header; test covers it |
| T0.09 | pytest suite (contract, engines, garment, reaction, privacy) | ✅ | Abdelrahim | 30 tests green with `AI_MODEL=stub` |
| T0.10 | vitest suite for TS modules (filter, mesh, reaction) | ✅ | Abdelrahim | 12 tests green, `tsc --noEmit` clean |
| T0.11 | GitHub Actions CI: backend (ruff + pytest), frontend (tsc + vitest), OpenAPI diff | ✅ | Abdelrahim | workflow green on `main` |
| T0.12 | `samples/` fixtures (person, 2 garments, size chart, events) | ✅ | Abdelrahim | used by tests and by the bench |
| T0.13 | Dockerfile (non-root, healthcheck) + docker-compose + Makefile | ✅ | Abdelrahim | `docker compose up` → `/health` ok |
| T0.14 | Risk register + roadmap docs | ✅ | Abdelrahim | R01–R15 and A01–A13 mapped to mitigations |

---

## P1 — AR Live MVP (browser, no server round-trip)

### P1.a Modules already in the repo

| ID | Task | Status | Owner | DoD |
|---|---|---|---|---|
| T1.01 | Keypoint index map + anchored landmarks (`pose/keypoints.ts`) | ✅ | Abdelrahim | 33-key index map, `extractAnchors` returns `ok\|no_person\|too_far\|low_visibility` |
| T1.02 | One-Euro filter (scalar + per-point, TS) | ✅ | Abdelrahim | convergence test monotonic, no NaN on equal timestamps |
| T1.03 | Anchor → garment quad, collar drop, scale, sitting mode via knees | ✅ | Abdelrahim | quad is counter-clockwise, stable when shoulders swap? — covered by mesh tests |
| T1.04 | Homography `squareToQuad` + `applyH` | ✅ | Abdelrahim | maps the 4 corners exactly, identity check |
| T1.05 | Reaction scorer (TS mirror of the Python classifier) | ✅ | Abdelrahim | same `state`/`held` hysteresis as backend |
| T1.06 | AR unit tests (12) | ✅ | Abdelrahim | `npm test` green in CI |

### P1.b To build

| ID | Task | Status | Owner | Depends on | DoD | Doc |
|---|---|---|---|---|---|---|
| T1.07 | `pose/pose_estimator.ts` — load `pose_landmarker_lite.task` from `public/models/`, `detectForVideo(video, tMs)` → 33 landmarks | ✅ | Abdelrahim + frontend | T1.01 | benchmark ≥ 25 fps on 720p on 2 laptops; no per-frame allocation | 05 §2 |
| T1.08 | `scripts/fetch_models.sh` — download the pinned `.task` (not committed) | ✅ | Abdelrahim | — | idempotent, checksum verified, documented in README | 05 §10 |
| T1.09 | `render/warp.ts` — WebGL homography shader + Canvas2D fallback | ✅ | Abdelrahim | T1.04 | draws a quad-warped RGBA texture; falls back when WebGL missing | 05 §5 |
| T1.10 | `render/compositor.ts` — z-order (torso under wrists), alpha blend, mirror transform | ✅ | Abdelrahim | T1.09 | mirrored video keeps garment aligned | 05 §6 |
| T1.11 | `overlay/TryOnOverlay.tsx` — `<video>` + `<canvas>` stack, camera lifecycle, cleanup | ✅ | frontend teammate | T1.07 | no leaked MediaStreamTrack after unmount | 05 §7 |
| T1.12 | `overlay/useTryOn.ts` — requestAnimationFrame loop: detect → smooth → quad → draw | ✅ | Abdelrahim | T1.07, T1.10 | 30 fps steady state; loop pauses when tab hidden | 05 §2 |
| T1.13 | `overlay/TryOnControls.tsx` — size slider, colour swatches, mirror, capture | ✅ | frontend teammate | T1.11 | controls write to state only, no re-render of the canvas | 05 §7 |
| T1.14 | Failure UX: camera denied / no camera / no person / too far / model load fail | ✅ | frontend teammate | T1.11 | each case shows a readable message and keeps the page usable | 05 §8 |
| T1.15 | First-frame + fps instrumentation (`performance.mark`, dev overlay) | ✅ | Abdelrahim | T1.12 | numbers match `13_Performance_Budget` methodology | 13 §4 |
| T1.16 | Colour-variant switch (recolour garment via canvas multiply) | ✅ | Abdelrahim | T1.13 | swaps texture without reloading the model | 07 §6 |
| T1.17 | Accessibility: keyboard control of controls, captions, `aria-live` status | ✅ | frontend teammate | T1.13 | axe scan clean on the overlay page | 05 §7 |
| T1.18 | AR acceptance run: 5 people × 3 garments × sitting/standing, 2 laptops | ⬜ | Abdelrahim | T1.07–T1.17 | checklist §AR green, first frame ≤ 3 s, ≥ 25 fps | 14 §4 |

**P1 exit:** `TryOnOverlay` renders a shirt that tracks the body at ≥ 25 fps, first frame ≤ 3 s, on Chrome and Edge on two machines.

---

## P2 — Photo Try-On (IDM-VTON on a free T4)

### P2.a Already in the repo

| ID | Task | Status | Owner | DoD |
|---|---|---|---|---|
| T2.01 | Async job model: `POST /tryon` → 202 `{job_id,eta_ms,queue_depth}`, `GET /jobs/{id}` | ✅ | Abdelrahim | contract tests cover accepted → done |
| T2.02 | In-process `asyncio.Queue` worker, single job at a time, 10-min TTL GC | ✅ | Abdelrahim | queue depth reported, expired job → 404 `job_not_found` |
| T2.03 | Model loader + VRAM policy (`auto` → IDM-VTON ≥ 14 GB, CatVTON 6–13 GB, stub on CPU) | ✅ | Abdelrahim | `detect_device()` unit-tested for 3 tiers |
| T2.04 | IDM-VTON / CatVTON wrapper (`service.py`, `CATEGORY_PROMPTS`, negative prompt) | ✅ | Abdelrahim | image→image call with mask-free garment conditioning |
| T2.05 | Garment preprocessing: alpha reuse → rembg → chroma-key → cleanup → crop → 768×1024 letterbox | ✅ | Abdelrahim | `test_garment_prep.py` green, quality gates `0.08…0.85` coverage |
| T2.06 | Request validation: category enum, size limit, base64 decode, image sanity | ✅ | Abdelrahim | each error code in `12_API_Reference` has a test |
| T2.07 | Payload cap 12 MB + rate limit 4 jobs/min + queue cap | ✅ | Abdelrahim | 413 `payload_too_large`, 429 `rate_limited` |
| T2.08 | Privacy: `retain=false` default, no payload in logs, `privacy` block in response | ✅ | Abdelrahim | `test_privacy.py` green |
| T2.09 | `scripts/download_model.py` (HF weights, pose lite) with disk guard | ✅ | Abdelrahim | refuses to fill C:, writes to `HF_HOME` |
| T2.10 | Kaggle notebook (`docs/kaggle/FitSphere_AI_Service.ipynb`): install, weights, uvicorn, cloudflared | ✅ | Abdelrahim | notebook runs top-to-bottom on T4 |
| T2.11 | OpenAPI spec `docs/openapi_v1.json` (8 paths) + CI diff | ✅ | Abdelrahim | CI fails if the spec drifts from the code |

### P2.b To build

| ID | Task | Status | Owner | Depends on | DoD | Doc |
|---|---|---|---|---|---|---|
| T2.12 | `idm_vton.py` real path: `StableDiffusionPipeline.from_pretrained("yisol/IDM-VTON", torch_dtype=fp16)` + `enable_attention_slicing()` | ⬜ | Abdelrahim | T2.03 | one real inference on T4 produces a saved PNG | 02 §3 |
| T2.13 | `catvton.py` real path (≤ 6 GB VRAM fallback) + `enable_vae_slicing()` | ⬜ | Abdelrahim | T2.12 | runs on the RTX 2060 without OOM | 02 §4 |
| T2.14 | `kaggle_bridge.py`: forward a job to the tunnel URL when `AI_TUNNEL_URL` is set | ⬜ | Abdelrahim | T2.02 | local API queues → T4 computes → result polled locally | 04 §6 |
| T2.15 | Pre/post-processing quality pass: pose crop, face preservation, result resize to input aspect | ⬜ | Abdelrahim | T2.12 | output matches input dimensions within ±1 px | 02 §6 |
| T2.16 | Timeout + failure taxonomy (`model_timeout`, `gpu_oom`, `model_not_loaded`) | ⬜ | Abdelrahim | T2.12 | job → `failed` with one of the codes, never a hang | 06 §7 |
| T2.17 | Run the Kaggle runbook end-to-end and write down the measured timings | ⬜ | Abdelrahim | T2.12 | p50/p95 filled into `13_Performance_Budget` | 04 |
| T2.18 | `overlay/PhotoTryOn.tsx` — upload/pick photo → progress bar → before/after slider | ⬜ | frontend teammate | T2.01 | works against the stub and against the tunnel | 06 §8 |
| T2.19 | `overlay/useTryOnJob.ts` — submit + poll with backoff, cancel, error mapping | ⬜ | frontend teammate | T2.18 | polling stops on `done`/`failed`, no leak | 06 §8 |
| T2.20 | Photo acceptance: 5 people × 3 garments on T4, p95 ≤ 8 s, checklist §Photo green | ⬜ | Abdelrahim | T2.12–T2.19 | recorded table in `13` | 14 §4 |

**P2 exit:** a real photo goes in, a realistic try-on comes out, from a free T4, in ≤ 8 s p95, reproduced by a teammate from the runbook alone.

---

## P3 — Size + Recommendations + Analytics

### P3.a Already in the repo

| ID | Task | Status | Owner | DoD |
|---|---|---|---|---|
| T3.01 | Size engine: weighted distance to size-chart ranges, per-category channel weights, fit shift | ✅ | Abdelrahim | `test_size_engine.py` green |
| T3.02 | Missing-measurement estimation from height/weight + confidence high/medium/low | ✅ | Abdelrahim | confidence drops when values are estimated |
| T3.03 | Human-readable `reason` string per recommendation | ✅ | Abdelrahim | explains which channel decided |
| T3.04 | Recommender: content-based cosine over one-hot features + recency decay + reaction re-rank | ✅ | Abdelrahim | `test_recommender.py` green |
| T3.05 | Cold start → popularity fallback; diversity slot; outfit pairing | ✅ | Abdelrahim | new user gets non-empty list |
| T3.06 | `PUT /catalog/snapshot` + `POST /events` | ✅ | Abdelrahim | snapshot round-trips, events accepted count |
| T3.07 | Analytics aggregation + `POST /analyze` | ✅ | Abdelrahim | store metrics shape per `03` |
| T3.08 | Group-offer suggestions with absolute score + `basis`/`confidence` | ✅ | Abdelrahim | strong product test green |
| T3.09 | Contracts + schemas for all of the above in `schemas.py` and `openapi_v1.json` | ✅ | Abdelrahim | CI diff green |
| T3.10 | Unit tests for size, recommender, analyzer | ✅ | Abdelrahim | included in the 30 |
| T3.11 | Size chart fixture `samples/size_chart_top.json` + events fixture | ✅ | Abdelrahim | used in tests |
| T3.12 | `13_Performance_Budget` targets for these paths (< 50 ms, < 80 ms) | ✅ | Abdelrahim | measured in `benchmark.py` |
| T3.13 | `backend/scripts/benchmark.py` latency harness | ✅ | Abdelrahim | prints p50/p95 for ack and end-to-end |

### P3.b To build

| ID | Task | Status | Owner | Depends on | DoD | Doc |
|---|---|---|---|---|---|---|
| T3.14 | 30-case manual size set (3 categories × 10 bodies) and agreement script | ⬜ | Abdelrahim | T3.01 | agreement ≥ 80 %, mismatches reviewed | 08 §8 |
| T3.15 | Synthetic evaluation for recommend hit-rate@5 ≥ 0.45 | ⬜ | Abdelrahim | T3.04 | script + numbers committed | 09 §8 |
| T3.16 | Outfit pairing quality pass: category compatibility matrix | ⬜ | Abdelrahim | T3.05 | pairs are plausible per category, tested | 09 §5 |
| T3.17 | `size_chart` versioning + validation (bad chart → 422 `invalid_size_chart`) | ⬜ | Abdelrahim | T3.06 | bad payload tested | 08 §7 |
| T3.18 | Reaction → recommendation feedback loop (server side: `reaction` events accepted, folded into the re-rank) | ⬜ | Abdelrahim | T3.04 | a `reaction` event changes the next ranking | 09 §6 |
| T3.19 | P3 acceptance + numbers written into `13` and `09` | ⬜ | Abdelrahim | T3.14–T3.18 | exit criteria met | 16 |

**P3 exit:** size agreement ≥ 80 %, hit-rate@5 ≥ 0.45, analyze budget met.

---

## P4 — Facial reaction + polish

### P4.a Already in the repo

| ID | Task | Status | Owner | DoD |
|---|---|---|---|---|
| T4.01 | Blendshape → pos/neg score formulas (`score_frame`) | ✅ | Abdelrahim | `test_reaction_scorer.py` green |
| T4.02 | EMA smoothing + hysteresis (`state` vs `held`, `HOLD_SECONDS`) | ✅ | Abdelrahim | blink does not flip the label |
| T4.03 | Session aggregator (majority, else `normal`) | ✅ | Abdelrahim | 10 s window majority rule tested |
| T4.04 | TS mirror for the browser | ✅ | Abdelrahim | 4 vitest cases green |
| T4.05 | Privacy stance documented (opt-in, no frames stored) | ✅ | Abdelrahim | `11` covers consent + retention |

### P4.b To build

| ID | Task | Status | Owner | Depends on | DoD | Doc |
|---|---|---|---|---|---|---|
| T4.06 | `pose/face_landmarker.ts` — FaceLandmarker WASM + blendshape output at 15 fps | ⬜ | Abdelrahim | — | 52 blendshape names mapped, no CDN at runtime | 10 §4 |
| T4.07 | Opt-in toggle UI + consent copy + "analysis off" default | ⬜ | frontend teammate | T4.06 | off by default, remembered per session | 10 §2 |
| T4.08 | Feed the session label to `POST /events` as a `reaction` event | ⬜ | Abdelrahim | T4.06, T3.18 | label + confidence arrive at the API | 10 §6 |
| T4.09 | 5×3 clip evaluation set + agreement script (≥ 75 %) | ⬜ | Abdelrahim | T4.06 | confusion matrix committed | 10 §8 |
| T4.10 | Selfie segmentation for arm occlusion (AR phase 3) | ⬜ | Abdelrahim | T1.17 | arms drawn over the garment correctly | 05 §11 |
| T4.11 | Sitting-mode refinement (knee anchors, 0.55 point) with visual check | ⬜ | Abdelrahim | T1.03 | no garment drift when sitting | 05 §4 |
| T4.12 | Mobile browser pass: Android Chrome, iOS Safari | ⬜ | Abdelrahim + frontend | T1.18 | overlay works, or graceful "not supported" | 05 §8 |
| T4.13 | Sleeve deformation from elbow landmarks (nice-to-have) | ⬜ | Abdelrahim | T4.11 | elbows bend the sleeve mesh | 05 §11 |
| T4.14 | Reaction acceptance + privacy review | ⬜ | Abdelrahim | T4.09 | checklist §Reaction green | 14 |

**P4 exit:** reaction agreement ≥ 75 %, opt-in flow works, mobile at least degrades gracefully.

---

## P5 — Integration hardening

| ID | Task | Status | Owner | Depends on | DoD | Doc |
|---|---|---|---|---|---|---|
| T5.01 | C# `AiClient` in the .NET backend (typed, `HttpClient`, retries, timeout) | ⬜ | teammate (.NET) | P1–P4 | one class per endpoint group, key from config | 12 §5 |
| T5.02 | .NET `AI_SERVICE_URL` + `AI_INTERNAL_KEY` config wiring and health probe | ⬜ | teammate (.NET) | T5.01 | `/health` polled, graceful "AI offline" banner | 15 §2 |
| T5.03 | React product page: "Virtual Try-On" button opens the Live overlay with the product image | ⬜ | frontend teammate | T1.11 | button on the product page works end-to-end | 06 §8 |
| T5.04 | End-to-end demo path: product → Live Try-On → Photo Try-On → save → reaction → recommendation updates | ⬜ | all | T5.01–T5.03 | runs without manual steps | 16 |
| T5.05 | Load test: 20 concurrent jobs, queue behaviour, 429s under limit | ⬜ | Abdelrahim | P2 | results table, no crash | 13 §5 |
| T5.06 | Final benchmark table (AR fps, photo p50/p95 per device, size ms, rec ms, reaction ms) | ⬜ | Abdelrahim | T5.05 | in `13` and in the thesis | 13 |
| T5.07 | Error-contract audit: every .NET-visible code documented and tested | ⬜ | Abdelrahim | T5.01 | error table in `12` == code | 12 §2 |
| T5.08 | Security pass: secrets, CORS origins, auth on every route, dependency audit | ⬜ | Abdelrahim | P2 | checklist in `11` green | 11 |
| T5.09 | Docker image built and smoke-tested (stub) | ⬜ | Abdelrahim | T0.13 | `docker run` → `/health` ok | 15 |
| T5.10 | Docs frozen for submission (no TODO, version tags, changelog entry) | ⬜ | Abdelrahim | all | repo tagged `v1.0` | 15 |
| T5.11 | Defence demo script + fallback plan (if the T4 quota is gone → CatVTON local / stub) | ⬜ | Abdelrahim | T5.04 | rehearsed twice | 17 |

**P5 exit:** defence demo runs without manual intervention, all budgets recorded.

---

## Not in scope (v1) — do not create tasks for these

training a VTON model from scratch · real-time video diffusion in the browser · accessories (hats, bags, shoes) · native mobile apps · paid inference providers · writing to the main SQL database.

---

## Suggested order for one person

```
T2.12 → T2.13 → T2.17   (get the real model running — biggest risk first)
T1.07 → T1.09 → T1.12 → T1.11 → T1.13   (AR path)
T2.14 → T2.18   (tunnel + photo UI)
T3.14 → T3.15 → T3.18   (numbers that go in the thesis)
T4.06 → T4.08 → T4.09   (reaction, if time allows)
T5.*   (integration + demo)
```
