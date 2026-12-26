<div align="center">

# 🤖 AI-Service

### FitSphere AI · Artificial Intelligence & Virtual Try-On Microservice

**TRY · VISUALIZE · SHOP SMARTER**

![Status](https://img.shields.io/badge/Status-In%20Progress-7C3AED?style=for-the-badge&labelColor=000000)
![Python](https://img.shields.io/badge/Python-3.11%2B-3B82F6?style=for-the-badge&labelColor=000000)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&labelColor=000000)
![React](https://img.shields.io/badge/React-18%2B-61DAFB?style=for-the-badge&labelColor=000000)
![GPU](https://img.shields.io/badge/GPU-T4%20%2F%20RTX%202060-76B900?style=for-the-badge&labelColor=000000)

</div>

---

## 🎯 What this repo is

This is the **AI part** of FitSphere AI. It is a separate service from the .NET REST API and the React app:

| Repo | Owns | Stack |
|---|---|---|
| [`Documents`](../Documents) | Requirements, design, diagrams | Markdown / PDF / docx |
| `AI-Service` **(this repo)** | All intelligence: try-on, pose, size, recommendations, emotion | Python + FastAPI + React components |
| `Backend` (teammate) | Auth, catalog, cart, orders, payments | ASP.NET Core + EF Core + SQL Server |
| `Frontend` (teammate) | Customer & store UI | React + Bootstrap 5 |

The .NET backend calls this service over HTTP. Nothing in this repo writes to the main database directly; it is stateless and keeps only transient caches.

---

## ✨ The AI features (and where each one lives)

| # | Feature | Status | Docs |
|---|---|---|---|
| 1 | **AR Virtual Try-On (live camera)** — MediaPipe BlazePose 33 keypoints, One-Euro smoothing, mesh warp, alpha blend | 🟣 In progress | [`docs/01_Virtual_Try-On_Architecture.md`](docs/01_Virtual_Try-On_Architecture.md) · [`docs/05_AR_Try-On_Live_Overlay.md`](docs/05_AR_Try-On_Live_Overlay.md) |
| 2 | **AI Photo Try-On (IDM-VTON)** — diffusion try-on, high fidelity, runs in an offline batch on a T4 | 🟣 In progress | [`docs/02_IDM-VTON_Photo_Try-On.md`](docs/02_IDM-VTON_Photo_Try-On.md) · [`docs/04_Kaggle_GPU_Runbook.md`](docs/04_Kaggle_GPU_Runbook.md) |
| 3 | **Garment preparation** — background removal, alpha mask, category, normalization | 🟣 In progress | [`docs/07_Garment_Preparation.md`](docs/07_Garment_Preparation.md) |
| 4 | **Size recommendation** — measurement ↔ size-chart matching (priority-rule + regression fallback) | 🟣 In progress | [`docs/08_Size_Recommendation.md`](docs/08_Size_Recommendation.md) |
| 5 | **Personalized recommendations** — content-based + reaction signals | 🟣 In progress | [`docs/09_Recommendations.md`](docs/09_Recommendations.md) |
| 6 | **Facial reaction analysis** — liked / normal / did not like during try-on | 🟣 In progress | [`docs/10_Facial_Reaction_Analysis.md`](docs/10_Facial_Reaction_Analysis.md) |
| 7 | **AI Insights & contracts** — what .NET actually gets back | 🟣 In progress | [`docs/03_AI_Insights_and_Recommendation_System.md`](docs/03_AI_Insights_and_Recommendation_System.md) |

> 📌 **Nothing here is paid.** Every model is open-weights with a permissive or academic licence. No SaaS endpoints, no API keys, no per-request billing.

---

## 🧱 Repository layout

```
AI-Service/
├── docs/                           # 20 documents + Kaggle notebook + OpenAPI spec — read these first
├── frontend/                       # React/TS modules the teammate imports
│   ├── src/filters/                #   One-Euro filter
│   ├── src/pose/                   #   keypoint anchors + reaction scorer
│   ├── src/render/                 #   garment quad + homography
│   ├── src/overlay/                #   (P1) TryOnOverlay, TryOnControls, pose estimator
│   └── public/                     #   (P1) wasm / models served locally, no CDN at runtime
├── backend/                        # FastAPI AI service (Python)
│   ├── app/
│   │   ├── main.py                 #   ASGI entrypoint, lifespan warm-up
│   │   ├── api/                    #   routers + pydantic schemas
│   │   ├── core/                   #   config, logging, error types
│   │   ├── services/tryon/         #   job queue, model loader (VRAM policy), IDM-VTON / CatVTON wrapper
│   │   ├── services/analyzer/      #   store analytics + group-offer suggestions
│   │   ├── services/engines.py     #   size match + recommender ranking
│   │   ├── services/garment/       #   background removal, alpha cleanup, crop, quality gates
│   │   ├── services/emotion/       #   blendshape reaction classifier (EMA + hysteresis)
│   │   ├── utils/                  #   image helpers, base64 helpers
│   │   └── workers/                #   reserved (job queue currently lives in services/tryon/job_queue.py)
│   ├── scripts/                    #   download_model.py, benchmark.py, local_proxy.mjs
│   ├── tests/                      #   pytest (unit + contract, 30 tests)
│   └── models/                     #   git-ignored, downloaded weights live here
├── .github/workflows/ci.yml        #   backend lint+tests, frontend typecheck+tests, OpenAPI diff
├── samples/                        #   small demo assets (person, garment)
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── .env.example
└── requirements.txt
```

---

## 🚀 Quick start

### 1. Local without GPU (safe on any laptop)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev,cpu]"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open <http://localhost:8000/docs> for the Swagger UI. The `/health` endpoint reports which models are loaded and whether a GPU is present.

### 2. With GPU (RTX 2060 6 GB — slow but works)

```bash
export HF_HOME=D:/ai-models/hf        # weights must live on D:, C: has ~2 GB free
export HF_HUB_CACHE=D:/ai-models/hf/hub
pip install -e ".[dev,gpu]"
python scripts/download_model.py --model idm-vton
python scripts/download_model.py --model catvton     # the fallback
```

### 3. On Kaggle (the recommended way to run the heavy model)

See [`docs/04_Kaggle_GPU_Runbook.md`](docs/04_Kaggle_GPU_Runbook.md). Short version:

1. Open the notebook, set **GPU T4 ×1**.
2. Run the install cell — it starts the same FastAPI app exposed through a public `cloudflared` quick tunnel (no login, no paid plan).
3. The .NET backend just swaps `AI_SERVICE_URL` to the tunnel URL.

---

## 🔌 The contract in one screen

```http
GET  /api/v1/health         # { status, gpu, models_loaded, queue_depth }   (no auth)
POST /api/v1/tryon          # body: person (base64), garment (base64), category, options -> 202 { job_id, eta_ms }
GET  /api/v1/jobs/{id}      # { status: queued|running|done|failed, result, error? }
POST /api/v1/size/recommend # body: measurements, size_chart -> { size, confidence, reason }
POST /api/v1/recommend      # body: user history -> ranked product ids + scores
PUT  /api/v1/catalog/snapshot # body: product catalog snapshot -> { count }
POST /api/v1/events         # body: history events -> { accepted }
POST /api/v1/analyze        # body: analytics events -> store insights + group-offer suggestions
```

Every endpoint except `/health` requires the header `X-Internal-Key: <AI_INTERNAL_KEY>`.

Full schemas, status codes, error shapes and timeouts: [`docs/12_API_Reference.md`](docs/12_API_Reference.md).

---

## ⏱️ Performance targets (from the NFR document)

| Path | Target | How we hit it |
|---|---|---|
| Live AR overlay | **≤ 3 s** first frame, then 30 fps | client-side WASM BlazePose, no server round-trip |
| Photo try-on (T4, warm) | ~3–6 s per image | IDM-VTON fp16 + `enable_attention_slicing`, batch size 1 |
| Photo try-on (RTX 2060 6 GB) | 90–150 s per image | `enable_vae_slicing()`, no tile, accepted as fallback |
| Size recommendation | < 50 ms | pure Python scoring table |
| Recommendations | < 80 ms | precomputed feature vectors + cosine |
| Emotion classification | < 30 ms/frame | MediaPipe FaceLandmarker blendshapes + heuristic scorer (EMA + hysteresis) |

---

## 🔒 Privacy rules baked into the code

- **No face images or camera frames are stored.** The try-on request accepts an optional `retain: false` (default) which deletes the upload immediately after inference.
- Live AR runs fully **in the browser**; only the garment image is fetched from the store CDN.
- All built-out responses carry a `privacy` block describing what was kept, if anything.
- Logs never contain base64 payloads; they log hashes only.

See [`docs/11_Security_and_Privacy.md`](docs/11_Security_and_Privacy.md).

---

## 🛠️ Working conventions (same as `Documents`)

| Rule | How we do it |
|---|---|
| **File names** | `snake_case` files, `PascalCase` React components, no spaces. |
| **Commits** | Short + specific, e.g. `Add One-Euro filter to pose smoothing`. |
| **Branches** | `feat/*`, `fix/*`, `docs/*`; `main` is always green. |
| **PRs** | Any change > 50 lines or touching the API contract goes through a PR + review. |
| **Issues** | Use GitHub Issues for questions, missing endpoints, model choices. |
| **Never commit** | weights (`*.pth`, `*.ckpt`, `*.safetensors`, `models/`), `.env`, outputs, `.venv`, node_modules. |
| **Secrets** | Only in `.env` (local) or GitHub Actions secrets. `.env.example` documents every key. |

---

## 📚 Documentation index

| # | Document | What it answers |
|---|---|---|
| 00 | [`Product_Vision_and_Scope.md`](docs/00_Product_Vision_and_Scope.md) | Why the AI part exists, what's in scope, traceability to the Documents repo |
| 01 | [`Virtual_Try-On_Architecture.md`](docs/01_Virtual_Try-On_Architecture.md) | The two-mode try-on design, model choice rationale, data flow |
| 02 | [`IDM-VTON_Photo_Try-On.md`](docs/02_IDM-VTON_Photo_Try-On.md) | The main diffusion model: license, weights, pipeline, ops |
| 03 | [`AI_Insights_and_Recommendation_System.md`](docs/03_AI_Insights_and_Recommendation_System.md) | Store analytics, review signals, recommendation integration |
| 04 | [`Kaggle_GPU_Runbook.md`](docs/04_Kaggle_GPU_Runbook.md) | Step-by-step free-T4 operation, quota, tunnel, failure recovery |
| 05 | [`AR_Try-On_Live_Overlay.md`](docs/05_AR_Try-On_Live_Overlay.md) | The real-time browser try-on: pose, warp, masking, performance |
| 06 | [`Photo_Try-On_Flow.md`](docs/06_Photo_Try-On_Flow.md) | The asynchronous photo pipeline: upload → job → result |
| 07 | [`Garment_Preparation.md`](docs/07_Garment_Preparation.md) | Getting a clean garment image from a store product photo |
| 08 | [`Size_Recommendation.md`](docs/08_Size_Recommendation.md) | The algorithm that turns measurements into a size |
| 09 | [`Recommendations.md`](docs/09_Recommendations.md) | Personalized product & outfit ranking |
| 10 | [`Facial_Reaction_Analysis.md`](docs/10_Facial_Reaction_Analysis.md) | Liked / normal / did not like — how it works, consent, limits |
| 11 | [`Security_and_Privacy.md`](docs/11_Security_and_Privacy.md) | Camera frames, face data, retention, logging |
| 12 | [`API_Reference.md`](docs/12_API_Reference.md) | Every endpoint, schema, error, example |
| 13 | [`Performance_Budget.md`](docs/13_Performance_Budget.md) | The 3-second NFR, budgets, benchmark methodology |
| 14 | [`Testing_and_Quality.md`](docs/14_Testing_and_Quality.md) | Unit / contract / integration / acceptance tests |
| 15 | [`Deployment_and_DevOps.md`](docs/15_Deployment_and_DevOps.md) | Local, Docker, CI, branch strategy |
| 16 | [`Roadmap.md`](docs/16_Roadmap.md) | Phased delivery with milestones and owners |
| 17 | [`Risks_and_Mitigations.md`](docs/17_Risks_and_Mitigations.md) | AI-specific risks mapped to the project risk register |
| 18 | [`Glossary.md`](docs/18_Glossary.md) | Every term and acronym |
| 19 | [`Task_Breakdown.md`](docs/19_Task_Breakdown.md) | **96 granular tasks** with IDs, owners, dependencies and Definition of Done — the working checklist |

---

## 👥 Team

| Member | Role |
|---|---|
| **Ezzat Karem** | Team member |
| **Mo-AShe** | Team member |
| **Ahmed Bayomi** | Team member |
| **Zainap Shaapan** | Team member |
| **Abdelrahim Osama** | AI-Service owner |
| **Abdalrahman Ahmed Gaber** | Team member |

---

<div align="center">

**Made with 💜 by the FitSphere team**

</div>
