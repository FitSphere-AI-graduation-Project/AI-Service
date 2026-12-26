# 06 · Photo Try-On Flow (async job pipeline)

> The user uploads a selfie, picks a garment, waits, and gets a realistic try-on photo.
> This document is the end-to-end contract between the React app, the .NET backend, and the AI-Service.

---

## 1. Sequence

```
Customer          React app            .NET Backend             AI-Service (FastAPI)         GPU worker
   │                 │                      │                          │                         │
   │ tap Photo Try-On│                      │                          │                         │
   │                 │ POST /api/tryon/photo│                          │                         │
   │                 │ (auth + product id)  │                          │                         │
   │                 │─────────────────────▶│                          │                         │
   │                 │                      │ read person image url    │                         │
   │                 │                      │ read garment image url   │                         │
   │                 │                      │ POST /api/v1/tryon       │                         │
   │                 │                      │ (internal key, b64, cat) │                         │
   │                 │                      │─────────────────────────▶│ enqueue job             │
   │                 │                      │  202 { job_id, eta_ms }  │────────────────────────▶│
   │                 │  { job_id }          │◀─────────────────────────│                         │
   │                 │◀─────────────────────│                          │   running …             │
   │                 │ GET /api/tryon/photo/{job_id} (poll 1 s)        │                         │
   │                 │─────────────────────▶│ GET /api/v1/jobs/{id}    │                         │
   │                 │                      │─────────────────────────▶│  running / progress     │
   │                 │                      │◀─────────────────────────│                         │
   │                 │                      │                          │   done → result b64     │
   │                 │  { status: done, result_image }                  │◀────────────────────────│
   │                 │◀─────────────────────│◀─────────────────────────│                         │
   │ before/after    │                      │ (.NET optionally stores   │                         │
   │ slider          │                      │  result in blob storage)  │                         │
```

> For direct integration (AI-Service called by the .NET backend, no extra .NET endpoints yet), the .NET backend can call `POST /api/v1/tryon` and poll `GET /api/v1/jobs/{id}` directly — the shapes are identical.

---

## 2. Request (AI-Service direct API)

`POST /api/v1/tryon`

```http
Content-Type: application/json
X-Internal-Key: <shared secret>

{
  "person_image_b64": "<base64 jpeg/png>",
  "garment_image_b64": "<base64 png/jpeg>",
  "category": "upper",                 // upper | lower | full
  "options": {
    "steps": 30,
    "seed": 42,
    "strength": 1.0,
    "return_b64": true
  },
  "retain": false                       // privacy: never true in production
}
```

**Validation rules** (422 with a machine-readable `error.code`):

| Rule | Code |
|---|---|
| body ≤ 12 MB | `payload_too_large` |
| person ≥ 512 px shorter side | `person_too_small` |
| garment has visible foreground | `garment_not_isolated` |
| category in enum | `invalid_category` |
| image decodes | `invalid_image` |

---

## 3. Response

**Immediately (accepted):**

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "queued",
  "eta_ms": 5200,
  "queue_depth": 0
}
```

**Poll `GET /api/v1/jobs/{job_id}`:**

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "running",
  "progress": 0.45,
  "stage": "diffusion"
}
```

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "done",
  "result_image_b64": "<base64 png>",
  "inference_time_ms": 4380,
  "model_used": "idm_vton",
  "device": "cuda:0",
  "privacy": {"retained": false, "stored_files": 0}
}
```

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "failed",
  "error": {"code": "gpu_oom", "message": "CUDA out of memory", "retry_after": 30}
}
```

**Job states:** `queued → running → done | failed` (terminal). A job id is valid for **10 minutes**; after that it returns 404.

---

## 4. Timeouts and retries

| Parameter | Default | Meaning |
|---|---|---|
| `scene_timeout_ms` | 120000 | hard kill of a running inference |
| `queue_timeout_ms` | 30000 | job evicted if not started in 30 s |
| `retry_max` | 1 | OOM retried once after `empty_cache()` |
| `poll_interval_ms` (client) | 1000 | React polling interval |

On the RTX 2060 the `eta_ms` is ~120000; the UI shows a progress bar with "This may take about 2 minutes on this device".

---

## 5. The UI flow

1. **Pick / upload selfie** — camera capture or file. Client-side validation: min 512 px, face roughly centred (a simple face detection check with MediaPipe FaceDetector or a "looks fine" skip).
2. **Garment is already chosen** from the product page.
3. **Confirm** — shows the two thumbnails, "Try On" button, and a privacy note: *"Your photo is processed and discarded; it is only saved if you tap Save."*
4. **Progress** — steps: `queued`, `preparing garment`, `generating`, `finishing`.
5. **Result** — before/after slider, **Save** (downloads PNG locally), **Share** (Web Share API), **Try again** (new seed), **Try another garment**.

---

## 6. Client implementation notes (React)

```ts
// POST
const { job_id, eta_ms } = await fetch(`${AI_URL}/api/v1/tryon`, {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-Internal-Key": INTERNAL_KEY },
  body: JSON.stringify({ person_image_b64, garment_image_b64, category, options: { return_b64: true } }),
}).then(r => r.json());

// poll
while (true) {
  await sleep(pollInterval);
  const job = await fetch(`${AI_URL}/api/v1/jobs/${job_id}`, { headers }).then(r => r.json());
  if (job.status === "done") return job;
  if (job.status === "failed") throw new Error(job.error.message);
  setProgress(job.progress);
}
```

- Polling stops when the component unmounts (`AbortController`).
- Poll interval backs off: 1 s → 2 s → 3 s after 15 s (to protect the tunnel).
- Base64 images are ~1.5× the file size; the client downscales the selfie to **≤ 1024 px long side** before encoding (quality 0.9) — enough for a 768×1024 model input and keeps the payload < 2 MB.

---

## 7. Errors the UI must handle

| Code | HTTP | UI message |
|---|---|---|
| `payload_too_large` | 413 | "Photo is too big — try a smaller one." |
| `person_too_small` | 422 | "Please use a clearer photo (at least 512 px)." |
| `garment_not_isolated` | 422 | "This product photo can't be used — tell the store to upload a cleaner image." |
| `model_not_ready` | 503 | "AI is warming up, retry in a moment." |
| `queue_full` | 429 | "Too many requests — retry in {retry_after} s." |
| `gpu_oom` | 500 | "The AI ran out of memory — retry, or use Live Try-On." |
| `timeout` | 504 | "Generation took too long — retry." |

---

## 8. Storage rules

| Item | Default | When `retain=true` (opt-in) |
|---|---|---|
| person image | in memory only | written to `outputs/uploads/{job_id}.png` |
| result image | returned to the caller | written to `outputs/results/{job_id}.png` |
| job metadata | in memory (TTL 10 min) | same |

`retain=true` is used only by the .NET backend when the customer explicitly taps **Save**; in that case the blob storage belongs to the .NET side, not the AI-Service.

---

## 9. Tests

| Test | What it proves |
|---|---|
| `test_tryon_contract.py` | request/response shapes match `docs/12` |
| `test_validation.py` | every 422 code in §2 is produced |
| `test_job_lifecycle.py` | queued → done, TTL expiry → 404 |
| `test_privacy.py` | after a default request, `outputs/` is empty |
| `test_retry.py` | simulated OOM → one retry → success |
