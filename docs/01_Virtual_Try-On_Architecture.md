# 01 · Virtual Try-On Architecture

> The decision document. Why two modes, why these models, how data flows, and what each component owns.

---

## 1. The two modes

FitSphere try-on has a single user-facing button — **Try On** — that fans out to two engines depending on what the user is doing:

| | **Mode A — AR Live** | **Mode B — Photo AI** |
|---|---|---|
| Input | Live camera stream | One selfie + one garment image |
| Output | Live video with garment on the body | A single photo with the garment rendered on |
| Where it runs | 100% browser (client) | FastAPI + GPU model |
| Latency | ≤ 3 s to first frame, then 30 fps | 3–6 s (T4) / 90–150 s (RTX 2060) |
| Realism | Geometric (pose-warped overlay) | Photorealistic (diffusion re-render) |
| Works sitting / standing | Yes | Yes (any pose the model can see) |
| Privacy | Frame never leaves device | Upload is transient, `retain:false` by default |
| Failure mode | Degrades to "no overlay, keep camera" | Returns 503 + `retry_after`, UI shows retry |

The UI chooses the mode by context: **"Live Try-On"** opens Mode A; **"Photo Try-On"** opens Mode B. Both are available for every product.

---

## 2. Component map

### 2.1 Client-side (React, `frontend/`)

```
frontend/src/
├── pose/
│   ├── pose_estimator.ts       # MediaPipe BlazePose wrapper (tasks-vision)
│   ├── keypoints.ts            # named landmark indices: 11/12 shoulders, 23/24 hips
│   └── skeleton.ts             # optional skeleton debug drawing
├── filters/
│   └── one_euro_filter.ts      # adaptive low-pass smoothing for keypoints
├── render/
│   ├── mesh.ts                 # build triangle mesh from keypoints
│   ├── warp.ts                 # WebGL texture warp (or 2D canvas fallback)
│   └── compositor.ts           # alpha mask + z-order: garment behind/in front of body parts
├── overlay/
│   ├── TryOnOverlay.tsx        # <video> + <canvas> stack, camera lifecycle
│   ├── TryOnControls.tsx       # size, colour, mirror, capture, save, share
│   └── useTryOn.ts             # hook that wires pose → render loop
└── config/
    └── tryon.ts                # feature flags, thresholds, fps caps
```

### 2.2 Server-side (FastAPI, `backend/app/`)

```
backend/app/
├── main.py                     # ASGI app, lifespan (model warm-up), CORS, routers
├── api/
│   ├── routes_tryon.py         # POST /api/v1/tryon, GET /api/v1/jobs/{id}
│   ├── routes_size.py          # POST /api/v1/size/recommend
│   ├── routes_recommend.py     # POST /api/v1/recommend
│   ├── routes_analyze.py       # POST /api/v1/analyze
│   └── schemas.py              # pydantic v2 request/response models
├── core/
│   ├── config.py               # Settings (pydantic-settings), env-driven
│   └── logging.py              # JSON logs; never logs payloads
├── services/
│   ├── tryon/
│   │   ├── idm_vton.py         # IDM-VTON pipeline wrapper
│   │   ├── catvton.py          # CatVTON fallback wrapper
│   │   └── model_loader.py     # singleton loader, device policy, VRAM guard
│   ├── garment/preprocess.py   # background removal, alpha, category normalisation
│   ├── size/engine.py          # measurement ↔ size-chart matcher
│   ├── recommender/engine.py   # cosine ranking + re-rank by reaction
│   ├── emotion/classifier.py   # blendshape → liked/normal/did-not-like
│   └── analyzer/insights.py    # store analytics aggregation
├── workers/
│   ├── queue.py                # in-process asyncio job queue (MVP)
│   └── kaggle_bridge.py        # forward jobs to the T4 notebook endpoint
└── utils/
    ├── images.py               # open/resize/validate base64 images
    └── timing.py               # per-stage timers for the performance budget
```

---

## 3. Why these models (decision record)

We evaluated candidates against three hard filters (**free licence**, **runs on ≤ 6 GB VRAM for fallback**, **realistic output**).

| Candidate | Licence | VRAM | Quality | Verdict |
|---|---|---|---|---|
| **IDM-VTON** (Zheng et al., 2024) | CC-BY-NC-SA 4.0 (research OK) | ~16 GB fp16 (T4) | ★★★★★ — best open VTON | ✅ **Primary (photo mode)** |
| **CatVTON** (2024) | MIT | ~3–5 GB | ★★★★ | ✅ **Fallback (low VRAM)** |
| StableVITON | CC-BY-NC | ~12 GB | ★★★★ | ⛔ heavier than CatVTON for same class |
| DCI-VTON | CC-BY-NC | ~15 GB | ★★★★ | ⛔ no real-time or low-VRAM story |
| OOTDiffusion | CC-BY-NC | ~12 GB | ★★★★ | ⛔ heavier, no clear win |
| TryOnDiffusion (Google) | not open | — | ★★★★★ | ⛔ not available |
| Anywear / Decart | commercial | cloud only | ★★★★★ | ⛔ forbidden (paid service) |

**Decision:** IDM-VTON is the primary photo model, CatVTON is the fallback when GPU memory is < 8 GB. Both are imported from Hugging Face; weights are downloaded on first run and cached under `HF_HUB_CACHE`.

**Why not a single model for both?** A diffusion model cannot run in the browser at 30 fps; a geometric warp cannot re-render fabric. One model cannot satisfy both the NFR-7 (3 s) and the "realistic texture" NFR-3. The hybrid is the only design that satisfies both.

**Why not fine-tune on the team's data?** We have no proprietary dataset. IDM-VTON's zero-shot generalisation is sufficient; fine-tuning is listed in the roadmap as a later option only if evaluation shows systematic failure.

---

## 4. Data flows

### 4.1 Mode A — AR live (client only)

```
getUserMedia({video})
        │
        ▼
MediaPipe BlazePose (WASM) ──▶ 33 keypoints / frame
        │
        ▼
One-Euro filter (per-landmark, adaptive)
        │
        ▼
buildMesh(keypoints, garmentBox)   # shoulders, hips, chest anchors
        │
        ▼
warp(garmentTexture, mesh)         # WebGL: vertex + fragment shaders
        │
        ▼
compositor.draw(videoFrame, warpedGarment, mask)
        │   z-order: garment behind arms/head when keypoints say so
        ▼
<canvas> (visible overlay, 30 fps cap)
```

No network call after the garment texture is loaded. The garment image is fetched from the store CDN once.

### 4.2 Mode B — Photo AI (server, queued)

```
React: capture/upload selfie + pick garment
        │  POST multipart → /api/v1/tryon (base64 or file, category, options)
        ▼
FastAPI: validate → create job id → enqueue
        │  if queue depth > 0 → returns 202 { job_id, eta_ms }
        ▼
Worker: decode images → validate → garment preprocess (alpha mask)
        │
        ▼
Model loader: pick IDM-VTON (T4) or CatVTON (low VRAM)
        │
        ▼
inference (fp16, attention slicing) → result PNG
        │
        ▼
Job store: status=done, result (base64 or cached URL)
        │
React: GET /api/v1/jobs/{id} poll, or server-sent event
        ▼
Show before/after slider → optional "save" → "share"
```

---

## 5. The job model (why async)

The NFR says 3 s, but the RTX 2060 path cannot meet it. The job model lets the API behave consistently for both runtimes:

- `POST /api/v1/tryon` returns **immediately** with a `job_id` (200 if the model is already done and warm, 202 otherwise).
- `GET /api/v1/jobs/{id}` returns `{status: queued|running|done|failed, progress, result}`.
- Failed jobs are retried once, then 503 with `retry_after` (seconds).

For the fast T4 case, the worker completes before the first poll so users see 3–6 s; for the RTX 2060 case, the UI shows a progress bar instead of spinning.

---

## 6. Threading, memory, and warm-up

- The model is loaded **once** in the FastAPI `lifespan` and kept in memory (`model_loader.py` singleton).
- On T4 16 GB: fp16, `enable_attention_slicing()`, batch size 1.
- On RTX 2060 6 GB: `enable_vae_slicing()`, `torch.cuda.empty_cache()` between jobs, hard cap on concurrent jobs = 1.
- The client-side BlazePose WASM runs in a **web worker** so the main thread stays alive for the UI.

---

## 7. Interfaces with the rest of the system

| Interface | Direction | Format |
|---|---|---|
| .NET → AI-Service | `POST /api/v1/tryon` | JSON: base64 images + category + options |
| AI-Service → .NET | Same request response | `{ job_id, status, result_image_b64?, inference_time_ms }` |
| .NET → AI-Service | `POST /api/v1/size/recommend` | measurements + size chart |
| .NET → AI-Service | `POST /api/v1/recommend` | user event list / history |
| AI-Service → .NET | `POST /api/v1/analyze` | analytics events → insights |
| Browser → AI-Service | same URL base | CORS allowlist from config |

The contract is versioned (`/api/v1`) and never changes silently — see `docs/12_API_Reference.md` and the CI step that diffs the OpenAPI schema.

---

## 8. Deployment shapes

| Shape | Where the model runs | Who uses it |
|---|---|---|
| **Laptop dev** | FastAPI uvicorn on localhost, model on CPU/CUDA | developer, demo via `ngrok` |
| **Kaggle T4** | FastAPI in a notebook, exposed through tunnel | the recommended path for real demos |
| **Docker** | `docker compose up` — AI service + optional GPU profile | other team members / CI |

All shapes run the **same code**; only `AI_DEVICE`, `AI_MODEL`, and `AI_SERVICE_URL` differ.

---

## 9. Open questions (tracked in Issues)

- [ ] Should the photo try-on accept more than one garment (full outfit)? → currently `category: full` is the only multi-garment mode.
- [ ] Should the AR overlay support accessories (hats, glasses)? → out of scope for v1.
- [ ] Which tunnel gives the most stable free URL? → `cloudflared quick tunnel` preferred over ngrok (no login); see `docs/04`.

---

## 10. Related documents

- Model details → `docs/02_IDM-VTON_Photo_Try-On.md`
- Live overlay → `docs/05_AR_Try-On_Live_Overlay.md`
- Running on free GPU → `docs/04_Kaggle_GPU_Runbook.md`
- Contracts → `docs/12_API_Reference.md`
