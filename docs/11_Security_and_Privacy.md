# 11 · Security and Privacy

> NFR-4 — *"The platform should keep users' camera streams, facial information, and personal data safe from unauthorized access. Photos and videos should not be stored on the server unless the user chooses to save them."*
> This document is the AI-Service's side of that promise.

---

## 1. Data classification

| Data | Where it lives | Retention (default) |
|---|---|---|
| Live camera frames | **browser memory only** — never serialised to network | 0 |
| BlazePose / FaceLandmarker landmarks | browser memory only | 0 |
| Reaction label (`liked`/`normal`/`did_not_like`) | sent as one string per session | server keeps only aggregated counts |
| Selfie photo (Photo Try-On) | uploaded in the request body | deleted right after inference (`retain=false`) |
| Garment image | public product image (already on the store CDN) | public |
| Result image | returned in the response body | not stored (`retain=false`) |
| Job metadata (`job_id`, timings, status) | in-memory job store | 10 min TTL |
| Analytics events | `.NET` backend owns them; AI-Service aggregates and does not persist | — |

---

## 2. Threats and controls

| Threat | Control |
|---|---|
| Unauthorised access to the service | `X-Internal-Key` shared secret required on every endpoint except `/health`; key compared in constant time |
| Public tunnel leak (Kaggle / cloudflared) | the tunnel is only a transport; the key is the real gate; rate limit 4 jobs/min; payload ≤ 12 MB |
| Customer photo exfiltration from disk | default `retain=false`: images are processed from memory, the response is in memory; automated test asserts `outputs/` is empty after requests |
| Log leakage | logger filters never print base64 or PIL objects; only `job_id`, sizes, timings, hashes |
| Malicious image (decompression bomb, huge dimensions) | PIL `Image.MAX_IMAGE_PIXELS = 40_000_000`, dimension check before decode; reject 413 |
| Prompt / path injection in filenames | files are never named after user input; names are server-generated ids |
| SSRF | the service never fetches user-provided URLs — images arrive as bytes |
| Timing attacks on the key | `hmac.compare_digest` |
| Replayed / duplicate jobs | idempotency: same `Idempotency-Key` header returns the same job |

---

## 3. Transport

- Locally: HTTP on `127.0.0.1`.
- Over tunnel: HTTPS (cloudflared provides TLS).
- The .NET backend is expected to call it server-to-server; the browser never calls the AI-Service directly in production — the .NET backend proxies. (In dev, CORS allowlist is configurable via `AI_CORS_ORIGINS`.)

---

## 4. `retain` flag semantics

| `retain` | Upload | Result | Job record |
|---|---|---|---|
| `false` (default) | deleted after inference | in response only | 10 min in memory |
| `true` (opt-in by customer pressing **Save**) | written to `outputs/uploads/{job_id}.png` | written to `outputs/results/{job_id}.png` | same |

Even with `retain=true`, files older than `AI_RETAIN_HOURS` (default **24 h**) are deleted by a scheduled cleanup on service start and every hour.

The result image the customer "saves" is usually stored by the **.NET backend** in its blob storage (that is its responsibility, not ours) — the AI-Service's `retain` path is for debugging/demo.

---

## 5. Logging

```json
{"ts":"...","level":"info","event":"tryon.done","job_id":"tr_...","model":"idm_vton",
 "inference_time_ms":4380,"person_sha256":"ab12…","retained":false}
```

Forbidden in logs: base64 strings, image bytes, file paths with user data, the internal key.
The CI runs a log-scan test (`tests/test_logging.py`) that pipes a request and asserts no payload marker appears in captured logs.

---

## 6. Secrets

| Secret | Where | Who sees it |
|---|---|---|
| `AI_INTERNAL_KEY` | `.env` (local) / GitHub Actions secret / Kaggle notebook secret | AI-Service + .NET backend |
| `HF_TOKEN` (only if a gated model needs it) | never committed | the developer's environment |

`.env` is git-ignored; `.env.example` lists every variable with a dummy value.

---

## 7. Dependencies

- `pip install` uses pinned versions in `requirements.txt`.
- Weekly `pip audit` (CI) for known CVEs.
- Models are loaded from local cache only (`local_files_only=True` after the explicit download step) — **no surprise network fetch at inference**.

---

## 8. Checklist (to include in the defence demo)

- [ ] Open DevTools → Network during Live Try-On → **zero** requests while the overlay runs.
- [ ] Run Photo Try-On with `retain:false` → `outputs/` stays empty.
- [ ] Call `/api/v1/tryon` without the key → 401.
- [ ] Grep the log file for `data:image` → no matches.
- [ ] Toggle reaction analysis off → no `reacted` events.
