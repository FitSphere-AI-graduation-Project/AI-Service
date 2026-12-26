# 12 · API Reference (v1)

> The contract between the .NET backend / React app and the AI-Service.
> Base URL: `http://localhost:8000` (dev) or the tunnel URL.
> All endpoints except `/api/v1/health` require the header `X-Internal-Key: <AI_INTERNAL_KEY>`.

---

## Conventions

| Item | Rule |
|---|---|
| Format | JSON, UTF-8, `Content-Type: application/json` |
| Auth | `X-Internal-Key` (constant-time compare) → 401 `unauthorized` |
| Errors | `{"detail": {"code": "...", "message": "...", "retry_after": 30?}}` |
| Images | base64 (no data-URL prefix) in JSON |
| Time | ISO-8601 UTC |
| Version | path prefix `/api/v1`; breaking changes → `/api/v2` + 6-week overlap |
| Max body | 12 MB → 413 `payload_too_large` |
| CORS | allowlist from `AI_CORS_ORIGINS` (dev: `*`) |

### Error code catalogue

| HTTP | code | When |
|---|---|---|
| 400 | `invalid_request` | malformed JSON |
| 401 | `unauthorized` | missing/wrong internal key |
| 404 | `job_not_found` | unknown or expired job |
| 413 | `payload_too_large` | body > 12 MB |
| 422 | `validation_error` | schema violation (pydantic detail included) |
| 422 | `invalid_image` | base64 not decodable / not an image |
| 422 | `person_too_small` | person shorter side < 512 px |
| 422 | `garment_not_isolated` | garment alpha gate failed |
| 422 | `invalid_category` | not in `upper|lower|full` |
| 422 | `chart_empty` / `chart_unit_missing` | size chart problems |
| 429 | `rate_limited` / `queue_full` | rate limit / queue depth > `AI_QUEUE_MAX` |
| 500 | `gpu_oom` | CUDA OOM after retry |
| 503 | `model_not_ready` | model still loading (start-up) |
| 504 | `timeout` | inference exceeded `scene_timeout_ms` |

---

## 1. `GET /api/v1/health`

No auth. Response 200:

```json
{
  "status": "ok",
  "version": "1.0.0",
  "device": "cuda:0",
  "gpu": "Tesla T4",
  "vram_total_gb": 15.0,
  "models_loaded": ["idm_vton"],
  "queue_depth": 0,
  "uptime_s": 1820
}
```

`status` is `ok` or `warming_up`. The .NET backend should treat `warming_up` as "retry in 10 s".

---

## 2. `POST /api/v1/tryon`

Photo Try-On. **Always returns immediately** (200 if already computed synchronously on a fast GPU, 202 accepted otherwise — in both cases poll the job).

Request:

```json
{
  "person_image_b64": "…",
  "garment_image_b64": "…",
  "category": "upper",
  "options": {"steps": 30, "seed": 42, "return_b64": true},
  "retain": false
}
```

| Field | Type | Notes |
|---|---|---|
| `person_image_b64` | string | required, jpeg/png/webp |
| `garment_image_b64` | string | required, png preferred |
| `category` | enum | `upper | lower | full` |
| `options.steps` | int 10–50 | default 30 |
| `options.seed` | int | default random; logged |
| `options.return_b64` | bool | default true; if false the result is delivered by `result_url` |
| `retain` | bool | default false (see `docs/11`) |

Header `Idempotency-Key` (optional): same key → same job.

Response 200/202:

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "queued",
  "eta_ms": 5200,
  "queue_depth": 0
}
```

---

## 3. `GET /api/v1/jobs/{job_id}`

Response 200:

```json
{
  "job_id": "tr_01J9Z6Q7Y9K3M5VX2D0P8W4N1B",
  "status": "done",
  "progress": 1.0,
  "stage": "finished",
  "result_image_b64": "…",
  "inference_time_ms": 4380,
  "model_used": "idm_vton",
  "device": "cuda:0",
  "privacy": {"retained": false, "stored_files": 0}
}
```

`status` ∈ `queued | running | done | failed`. `stage` ∈ `queued | preparing_garment | diffusion | postprocess | finished`. A `failed` job includes `error: {code, message, retry_after?}`. 404 after TTL (10 min).

---

## 4. `POST /api/v1/size/recommend`

See `docs/08` for the algorithm. Request: `{customer, size_chart, garment_type}`. Response:

```json
{
  "size": "M", "confidence": "high", "runner_up": "L",
  "reason": "…",
  "details": {"chest": {"value": 96, "range": [92, 98], "distance": 0}},
  "inference_time_ms": 0.4
}
```

---

## 5. `POST /api/v1/recommend`

See `docs/09`. Request: `{user_id, context, history[], candidates[]?}`. Response: `{items[], strategy, cold_start, inference_time_ms}`.

---

## 6. `PUT /api/v1/catalog/snapshot`

```json
{"items": [{"id": "p_1093", "title": "Blue Oxford Shirt", "description": "…",
  "category": "upper", "color": "blue", "brand": "b7", "store_id": "s_12",
  "price": 299, "rating": 4.4}]}
```

Response: `{"accepted": 50, "replaced": true, "updated_at": "…"}`.

---

## 7. `POST /api/v1/events`

Batch of analytics events (see `docs/03` §2). Response: `{"accepted": 12, "rejected": 0}`.

---

## 8. `POST /api/v1/analyze`

Store insights. Request: `{"store_id", "from", "to", "events"[] or "events_file_ref", "cost_price"?}`. Response: see `docs/03` §3.2.

---

## 9. OpenAPI

FastAPI auto-serves the spec at `GET /openapi.json` and the Swagger UI at `GET /docs` (disabled when `AI_ENV=production`). CI diffs the generated spec against the committed `docs/openapi_v1.json`; a diff fails the build until the doc is updated in the same PR.

---

## 10. Example: calling from .NET (C#)

```csharp
// AppSettings: AI:ServiceUrl, AI:InternalKey
var req = new HttpRequestMessage(HttpMethod.Post, $"{_aiBase}/api/v1/tryon")
{
    Content = JsonContent.Create(new { person_image_b64 = personB64, garment_image_b64 = garmentB64,
                                      category = "upper", options = new { return_b64 = true },
                                      retain = false })
};
req.Headers.Add("X-Internal-Key", _aiKey);
var res = await _http.SendAsync(req);
var job = await res.Content.ReadFromJsonAsync<TryOnJobResponse>();
```

---

## 11. Example: calling from React (TypeScript)

```ts
const res = await fetch(`${AI_URL}/api/v1/tryon`, {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-Internal-Key": KEY },
  body: JSON.stringify({ person_image_b64, garment_image_b64, category: "upper" }),
});
const { job_id } = await res.json();
```
