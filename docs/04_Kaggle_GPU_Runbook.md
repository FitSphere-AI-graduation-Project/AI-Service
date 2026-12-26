# 04 · Kaggle GPU Runbook (free T4)

> How to run the heavy model **without burning the laptop GPU and without paying a cent.**
> This is the recommended operational path for demos and evaluation.

---

## 1. Why Kaggle and not the laptop

| | Dev laptop (RTX 2060 6 GB) | Kaggle T4 (16 GB) |
|---|---|---|
| Cost | electricity | **free** (30 h GPU / week, ~12 h max per session) |
| IDM-VTON fit | does not fit fp16 at full res | fits comfortably |
| Latency | 90–150 s per image | 3–6 s per image |
| Setup | local install | notebook + 1 cell |
| Session life | always on | resets when the session ends → new tunnel URL |

The laptop stays the **development** machine; Kaggle is the **inference** machine.

---

## 2. One-time setup

### 2.1 On Kaggle

1. Create a **Kaggle account** (free).
2. `Code` → `New Notebook`.
3. Right sidebar: **Accelerator → GPU T4 ×1**.
4. **Internet → On** (needed to download weights and expose the tunnel).
5. Optionally enable `Save & Run All` or keep it interactive (interactive recommended for demos).
6. Add the notebook from `docs/kaggle/FitSphere_AI_Service.ipynb` (kept in the repo under `docs/kaggle/`), or paste its two cells from §3.

### 2.2 Local env required for the *tunnel* approach

The notebook exposes the FastAPI app with a **Cloudflare quick tunnel** (no account, no login, random `*.trycloudflare.com` URL).

```bash
# install once on the laptop
winget install --id Cloudflare.cloudflared    # Windows
```

> Why cloudflared over ngrok: ngrok now requires an account + authtoken; cloudflared quick tunnels do not.

---

## 3. The notebook cells (copy-paste ready)

### Cell 1 — install + start the service

```python
!pip -q install fastapi uvicorn pillow numpy huggingface_hub diffusers accelerate transformers safetensors
!git clone https://github.com/FitSphere-AI-graduation-Project/AI-Service.git ai-service 2>/dev/null || (cd ai-service && git pull)

import os, subprocess, time, sys
os.environ["AI_DEVICE"] = "cuda"
os.environ["AI_MODEL"] = "idm_vton"
os.environ["HF_HOME"] = "/kaggle/working/hf"

# warm-up the model before exposing the port (so the first request isn't the 10-min download)
sys.path.insert(0, "/content/ai-service/backend")
subprocess.run([sys.executable, "/content/ai-service/backend/scripts/download_model.py", "--model", "idm-vton"], check=True)

server = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd="/content/ai-service/backend",
)
time.sleep(8)
print("AI service PID:", server.pid)
```

### Cell 2 — open the tunnel and print the URL

```python
!wget -q -c -nc https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O /content/cloudflared
!chmod +x /content/cloudflared
!nohup /content/cloudflared tunnel --url http://127.0.0.1:8000 --no-autoupdate > /content/tunnel.log 2>&1 &

import time, re
time.sleep(12)
log = open("/content/tunnel.log").read()
url = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log)
print("PUBLIC AI SERVICE URL:", url.group(0) if url else "NOT FOUND — re-run cell 2")
```

The printed URL is what the .NET backend uses as `AI_SERVICE_URL`:

```jsonc
// appsettings.Development.json  (teammate's repo)
"AI": { "ServiceUrl": "https://abc-def.trycloudflare.com" }
```

---

## 4. Health check before telling the team

```bash
curl https://abc-def.trycloudflare.com/api/v1/health
# {"status":"ok","gpu":"Tesla T4","models_loaded":["idm_vton"],"queue_depth":0}
```

If `models_loaded` is empty, the service is still warming up — wait 1–2 min, then retry.

---

## 5. Session lifecycle

| Event | What happens | What to do |
|---|---|---|
| Kaggle session starts | fresh VM | run Cell 1 (downloads weights ~5–10 min) then Cell 2 |
| Session reaches 12 h (or idle ~20 min) | VM killed, **tunnel URL dies** | re-run Cell 2 → new URL → update .NET config |
| Weekly 30 h quota exhausted | GPU unavailable | fall back to local RTX 2060 (`AI_MODEL=catvton`) or CPU |
| Tunnel process crashes | `/api/v1/health` unreachable | re-run Cell 2 |
| Weights re-downloaded every session | normal (Kaggle working dir is ephemeral) | optionally cache on a Kaggle Dataset (see §6) |

### 5.1 Keeping the session alive

Kaggle disconnects interactive sessions after ~20 min without interaction. A tiny heartbeat cell prevents it during a demo:

```python
# Cell 3 — optional keep-alive during a demo
import time, requests
while True:
    try:
        requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
    except Exception:
        pass
    time.sleep(240)
```

Stop the cell (interrupt) when the demo ends — do not leave it overnight (quota).

---

## 6. Optional: cache the weights in a Kaggle Dataset

Re-downloading 7–9 GB every session wastes 5–10 min and bandwidth.

1. First run: after Cell 1, `!zip -r /kaggle/working/idm_vton_weights.zip /kaggle/working/hf`.
2. Upload it as a **Kaggle Dataset** (`New Dataset` → upload zip).
3. In the notebook: add the dataset, then unzip into `HF_HOME` before starting the service:

```python
!unzip -q /kaggle/input/idm-vton-weights/idm_vton_weights.zip -d /kaggle/working/
```

Saves ~8 min per session. The zip is **not** committed to GitHub (licence + size rules).

---

## 7. Alternative: run the tunnel from the laptop to Kaggle

If the .NET backend runs on the laptop and the tunnel URL keeps changing, run a **reverse proxy** locally:

```
.NET backend ──http://localhost:8001──▶ local reverse proxy ──https──▶ Kaggle tunnel
```

The proxy is a 20-line `uvicorn` app (`backend/scripts/local_proxy.py`) that reads the tunnel URL from a `.env` file. Update the `.env` once after each Kaggle restart; the .NET side never changes.

---

## 8. Fallback: laptop GPU (RTX 2060 6 GB)

```bash
export AI_DEVICE=cuda
export AI_MODEL=catvton        # IDM-VTON does not fit 6 GB in fp16
export HF_HOME=D:/ai-models/hf
export HF_HUB_CACHE=D:/ai-models/hf/hub
uvicorn app.main:app --port 8000
```

Expected latency: **90–150 s per image**, one job at a time, `torch.cuda.empty_cache()` after each. This is the "demo on the laptop without internet" path.

---

## 9. Security notes for the tunnel

- The tunnel is **public**. The API must therefore:
  - require the `X-Internal-Key` header on every endpoint except `/health` (value from `.env`, shared with the .NET backend);
  - reject payloads > 12 MB;
  - never log payloads;
  - rate-limit: max 4 jobs/minute per key (in-memory token bucket).
- A quick tunnel URL is unguessable, but that is **not** authentication — the internal key is.
- Do not put customer photos in a public `result_url`; the result is returned inline (base64) or via a short-lived token.

---

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `CUDA out of memory` on Kaggle | second process holding the GPU | restart session; never load both models |
| Tunnel URL prints `NOT FOUND` | cloudflared still starting | wait 10 s, `cat /content/tunnel.log` |
| `Tunnel not found` from the browser | old URL after restart | re-run Cell 2 |
| First request hangs 10 min | weights still downloading | check Cell 1 output; wait for `download_model` exit |
| `502` from tunnel | uvicorn not running | check Cell 1 output; re-run |
| Quota error | 30 h/week used | use RTX 2060 fallback until Monday |
| `torch.cuda.is_available() == False` | GPU accelerator not selected | right sidebar → GPU T4 |
