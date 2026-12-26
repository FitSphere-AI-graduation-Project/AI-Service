# 00 · Product Vision and Scope

> **FitSphere AI — the AI half of the platform.**
> This document explains *why* the AI-Service exists, *what* it owns, and *how* it traces back to the `Documents` repo. Read this before any other file.

---

## 1. Where this fits in the product

FitSphere AI is an inclusive virtual clothing try-on platform that unites multiple stores in one app. Customers browse, **virtually try on** clothes, compare prices, join group buys, and get personalized recommendations.

The AI-Service is the engine that makes the **"virtual try-on"** sentence real. It owns exactly five capabilities:

| # | Capability | Functional requirement it serves |
|---|---|---|
| 1 | **AR Virtual Try-On** (live camera) | FR-6: AR try-on using the device camera, switch size/color, save/share a photo |
| 2 | **AI Photo Try-On** (diffusion) | FR-6, NFR-3: "display clothes as realistically as possible, with proper positioning, size, colors, textures, and movement" |
| 3 | **Size Recommendation** | FR-3: recommend the best-fitting size from body measurements + product size chart |
| 4 | **Personalized Recommendations** | FR-8: product and outfit recommendations from user activity and try-on reactions |
| 5 | **Facial Reaction Analysis** | FR-7: classify the customer's reaction during try-on as liked / normal / did not like |

Everything else (auth, catalog, cart, orders, payments, group buying, reviews) belongs to the .NET backend, not here. If a requirement does not change what the model or the overlay does, it is out of scope.

---

## 2. The one-sentence product promise

> *"Pick a shirt in the store, press **Try On**, and see that exact shirt on your body — in real time from the camera, or as a near-photorealistic image from a single selfie."*

The consumer-facing measure of success is: **does the garment look like it is really on the person** (proper position, size, colour, texture, movement) — the NFR-3 wording.

---

## 3. Design constraints that shaped every decision

| Constraint | Source | Consequence for this repo |
|---|---|---|
| **3-second response time** | NFR-7 | Live AR must run **client-side** (WASM, 30 fps, no round-trip). Photo try-on is allowed to be slower but is queued and streamed with progress. |
| **No paid services** | Project rule (user) | Open-weights only: Apache-2.0 / MIT / CC-BY-NC-SA. No paid APIs, no per-request billing, no cloud GPU bills. |
| **Quality "same as Anywear / Decart"** | User requirement | Diffusion model (IDM-VTON) for the photo path — it is the realistic-output engine; the AR path is honest about being an approximation. |
| **Works on a laptop** | User hardware | Client-side AR on CPU; photo path on a free T4 when possible, RTX 2060 6 GB as degraded mode. |
| **Inclusive / accessible** | NFR-1, NFR-2 | Try-on must work **sitting or standing**, one-handed, no special body positions; keyboard focusable; no fine motor gestures required. |
| **Privacy by default** | NFR-4 | Camera frames never leave the browser; photos are not stored unless the user saves; new `retain` flag defaults to false. |
| **Portability** | NFR-5 | Works on desktop, tablet, mobile browsers; no special hardware. |

---

## 4. What "same quality as Anywear" means in practice

Anywear (Decart) is a *real-time video diffusion* product. Its look is:

1. The garment is **spatially correct** — it bends with the body, follows the shoulders and sleeves.
2. Lighting and **fabric texture** are re-rendered, not pasted.
3. Holes/occlusions are handled — the garment hides what is behind it, the body hides what is behind the body.
4. It runs fast because it runs on **GPUs the vendor owns**.

We replicate this with a **two-mode hybrid**:

| Mode | How it reaches "realism" | Honest limitation |
|---|---|---|
| **Live AR** (`docs/05`) | BlazePose skeletons + One-Euro smoothing + mesh warp + proper alpha compositing. Runs at 30 fps in the browser. | It is a *geometric* overlay: it follows the body, but fabric lighting is approximated. |
| **Photo AI** (`docs/02`) | **IDM-VTON** diffusion model re-renders the person wearing the garment. Full texture, folds, lighting. | 3–6 s on a T4, 90–150 s on RTX 2060. |

The product answers "Anywear quality" through the **Photo AI** path, and answers "live camera" through the **AR** path. The UI offers both, clearly labelled.

---

## 5. Architecture at a glance

```
┌──────────────────────────── Browser (React) ────────────────────────────┐
│                                                                          │
│  ① AR Try-On  (client-side, 30 fps, no server)                           │
│     <video> → MediaPipe BlazePose (WASM) → 33 keypoints                  │
│            → One-Euro filter → mesh warp (WebGL/2D) → alpha composite    │
│                                                                          │
│  ② Photo Try-On  (server-side, queue)                                    │
│     selfie + garment ──POST /api/v1/tryon──▶  FastAPI  ──▶ job queue     │
│                                                │                         │
│                                                ▼                         │
│                                     IDM-VTON (T4 / RTX 2060)            │
│                                                │                         │
│                                    result ◀────┘  (poll /api/v1/jobs)    │
└─────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
                    .NET Backend (teammate)
              auth · catalog · cart · orders · payments
                                │
                                ▼
                        SQL Server + Blob storage
```

The AI-Service is **stateless** with respect to business data. It does not know who the user is; the .NET backend forwards the minimal payload it needs and stores the result.

---

## 6. Traceability to `Documents`

| Document in `Documents` | What it says about AI | Where we answer it |
|---|---|---|
| `Functional_Requirements_Final (3).docx` FR-3 | Recommend best-fitting size | `docs/08` |
| FR-6 | AR try-on, switch size/color, save/share photo | `docs/01`, `docs/05`, `docs/06` |
| FR-7 | Facial expression → liked / normal / did not like | `docs/10` |
| FR-8 | Personalized product & outfit recommendations | `docs/09` |
| FR-17 | Analytics: viewed, tried-on, purchased, review signals, offer suggestions | `docs/03` |
| `FitSphere_Non_Functional_Requirements` NFR-1/2 | Inclusive, sitting or standing | `docs/05`, `docs/07` |
| NFR-3 | Realistic positioning, size, colors, textures, movement | `docs/02`, `docs/05` |
| NFR-4 | Camera/face safety, no storage unless saved | `docs/11` |
| NFR-7 | 3-second response | `docs/13` |
| `FitSphere_AI_Risk_Analysis v2.pdf` R03, R04, R10 | Try-on fails on devices, unrealistic garments, slow AI | `docs/17` |
| `Inclusive_Virtual_Clothing_Try-On_Platform.docx` | Product narrative (AR + emotion + size + recommendations) | all |

---

## 7. Out of scope (explicitly)

- Authentication, profile, roles → `.NET` backend.
- Product catalog, search, cart, orders, payment, group buying → `.NET` backend.
- The main database schema (ERD) → `.NET` backend.
- Training a model from scratch — we use **pretrained open-weights** and fine-tune only if evidence demands it.
- Mobile native apps — the try-on works in mobile browsers (NFR-5).
- Paid cloud inference (runpod, Replicate, Replicate-hosted VTON) — **forbidden by the "no paid services" rule**.

---

## 8. Success criteria

| Criterion | Measurable target |
|---|---|
| AR overlay is usable | first painted frame ≤ 3 s after camera permission; ≥ 25 fps steady-state on a mid-range laptop CPU |
| Photo try-on is convincingly realistic | human spot-check of ≥ 40 pairs: garment clearly the right one, body silhouette preserved, no visible seam |
| Size recommendation | agrees with a chosen garment size on ≥ 80% of a 30-case manual test set |
| Recommendations | ≥ 2× higher click-through than popularity baseline on synthetic test data |
| Privacy | zero person images persisted by default; verified by an automated test that scans the upload folder |
| Performance | p95 photo latency ≤ 8 s on T4; ≤ 150 s on RTX 2060 |
