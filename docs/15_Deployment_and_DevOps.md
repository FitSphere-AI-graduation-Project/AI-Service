# 15 · Deployment and DevOps

> How to run the service locally, in Docker, on Kaggle, and how the repository is wired.

---

## 1. Environments

| Env | Where | Model | Who |
|---|---|---|---|
| **dev** | laptop, `uvicorn --reload` | stub or CatVTON on GPU | developers |
| **demo** | Kaggle T4 + cloudflared tunnel | IDM-VTON | team demos |
| **docker** | any machine with Docker | configurable | teammates / CI |
| **laptop-fallback** | RTX 2060 6 GB | CatVTON | offline demo |

Configuration is **environment variables only** (`.env` file loaded by pydantic-settings). No config is hardcoded.

---

## 2. Local (dev)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,cpu]"            # or ".[dev,gpu]"
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
```

Fastest path to a green API: `AI_MODEL=stub` — no weights download, same endpoints.

---

## 3. Docker

`docker-compose.yml`:

```yaml
services:
  ai-service:
    build: .
    ports: ["8000:8000"]
    env_file: .env
    volumes:
      - D:/ai-models:/models        # host weight cache (Windows path; adjust on Linux)
    # for NVIDIA GPU machines uncomment:
    # deploy: { resources: { reservations: { devices: [{ capabilities: [gpu] }] } } }
```

`Dockerfile` (multi-stage):

1. `python:3.11-slim` base
2. install `requirements.txt` (CPU wheels by default)
3. copy `backend/`
4. non-root user `appuser`
5. `HEALTHCHECK CMD curl -f http://localhost:8000/api/v1/health`
6. `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]`

GPU images use `nvidia/cuda:12.x-runtime` — documented as an optional variant; the default image is CPU-safe for CI.

---

## 4. Kaggle / tunnel deployment

See `docs/04_Kaggle_GPU_Runbook.md` for the full runbook. The essentials:

- the **same FastAPI app** is started inside the Kaggle notebook;
- `cloudflared quick tunnel` exposes it;
- the tunnel URL is handed to the .NET backend via `AI_SERVICE_URL`;
- the internal key is still required.

---

## 5. Repository and branch model

```
main ──────────●──────────●──────────●──────   (always green, protected)
                ╲        ╱            ╲
feat/ar-overlay  ●──●──●
fix/size-tiebreak        ●──●
docs/runbook                   ●
```

| Branch | Purpose |
|---|---|
| `main` | protected, deployable, CI green |
| `feat/<slug>` | new feature |
| `fix/<slug>` | bug fix |
| `docs/<slug>` | documentation only |
| `chore/<slug>` | tooling, deps |

- Every change to `main` goes through a **PR** (even solo, for the audit trail).
- PR title: `feat: add One-Euro filter` (conventional prefix).
- Squash merge.
- Releases: annotated tag `v1.x.x` (semver; `/api/v1` is the contract version).

---

## 6. Secrets in CI

| Secret | Use |
|---|---|
| `HF_TOKEN` | only if a gated model is downloaded in a workflow (not needed for stub tests) |

No deployment secrets are stored: there is no paid infrastructure.

---

## 7. Release checklist

- [ ] `pytest` + `vitest` green locally
- [ ] `docs/openapi_v1.json` regenerated if API changed
- [ ] CHANGELOG entry added
- [ ] tag `vX.Y.Z` pushed
- [ ] release notes mention model versions (`idm_vton`, `catvton`, `pose_landmarker_lite`)

---

## 8. Monitoring & logs

- JSON logs to stdout; 12-factor style.
- Each request logs `event`, `job_id`, timing, status — never payloads.
- `/api/v1/health` is the liveness probe; `/api/v1/health?verbose=1` adds `queue_depth`, `last_job_ms`.
- Disk guard: if `outputs/` grows > 1 GB (should not with `retain=false`), a cleanup job deletes files older than `AI_RETAIN_HOURS`.
