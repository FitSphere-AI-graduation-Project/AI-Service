# 02 · IDM-VTON — Photo Try-On Model

> The engine behind "Photo Try-On". Everything about the model: what it is, licensing, how we call it, what can go wrong.

---

## 1. What the model is

**IDM-VTON** (Improving Diffusion Models for Authentic Virtual Try-On, Zheng et al., 2024) is a diffusion-based virtual try-on model. Given a **person image** and a **garment image**, it generates the person *wearing* that garment while preserving pose, identity, and background.

Key ideas we rely on:

| Mechanism | Why it matters |
|---|---|
| **Dual text/garment encoder** | The garment's texture and the try-on prompt ("a photo of a person wearing a t-shirt") are both encoded. |
| **Garment UNet (new attention layers)** | The garment features are injected into the UNet so texture stays sharp. |
| **Masked reference attention** | The model sees the person's "protected" regions (face, hands) unmasked and the try-on area masked. |
| **Image prompt adapter** | Low-rank adapter keeps the aesthetic of the person image. |

**Inputs:** person image (768×1024 recommended), garment image (768×1024, clean background preferred), a short category prompt (`upper`, `lower`, `dress`), and an optional mask of the try-on region (we supply the default "auto-mask" from the model).

**Output:** a single image of the same person wearing the garment.

---

## 2. Licence and attribution

| Item | Value |
|---|---|
| Licence | **CC-BY-NC-SA 4.0** — non-commercial, share-alike, attribution |
| Academic use | ✅ Allowed — this is a graduation project (non-commercial, research) |
| Commercial use | ⛔ Not allowed without a separate licence |
| Attribution required | Yes — cite in the report and in `docs/credits` |
| Redistribution | Share-alike — do **not** commit weights to this repo |

**Attribution line to use in the thesis / README:**

> Zheng, Y., et al. *Improving Diffusion Models for Authentic Virtual Try-on in the Wild.* ECCV 2024. Model released under CC-BY-NC-SA 4.0. Used for non-commercial academic research.

Because the licence is share-alike and NC, the code that *uses* it stays ours; the weights are **never** committed and are downloaded at runtime from the official Hugging Face repository (see §3).

---

## 3. Where the weights come from

| Source | Repository | Notes |
|---|---|---|
| Official HF mirror | `yisol/IDM-VTON` | pipeline configs: `unet`, `unet_encoder`, `text_encoder_2`, `image_encoder`, `vae` |
| Base SD | `stabilityai/stable-diffusion-xl-base-1.0` (adapter over SDXL) | pulled automatically by `diffusers` |

Our downloader script (`backend/scripts/download_model.py`) wraps `huggingface_hub.snapshot_download` and places everything under:

```
D:/ai-models/hf/                  ← HF_HOME
└── hub/
    └── models--yisol--IDM-VTON/  ← HF_HUB_CACHE
```

> ⚠️ **C: drive has ~1.9 GB free on the dev laptop.** The environment must export `HF_HOME` and `HF_HUB_CACHE` to `D:/ai-models/...` before the first download. The downloader refuses to run if the target is on C: and free space < 20 GB.

Rough sizes: SDXL base + VTON adapters ≈ 7–9 GB on disk. Download is ~5–10 min on a home connection; resume is supported by `huggingface_hub`.

---

## 4. How we call it

```python
# backend/app/services/tryon/idm_vton.py  (excerpt)
from diffusers import StableDiffusionPipeline
from diffusers.utils import load_image
import torch

pipe = StableDiffusionPipeline.from_pretrained(
    "yisol/IDM-VTON",
    torch_dtype=torch.float16 if device == "cuda" else torch.float32,
    cache_dir=settings.hf_hub_cache,
).to(device)

pipe.enable_attention_slicing()          # T4 16 GB OK
# pipe.enable_vae_slicing()              # only needed on <= 8 GB cards

result = pipe(
    prompt="a photo of a person wearing a t-shirt",
    negative_prompt="monochrome, lowres, bad anatomy, worst quality, low quality",
    image=person_image,                  # PIL.Image, person
    mask_image=mask,                     # try-on region mask
    garment_image=garment_image,         # PIL.Image, clean garment
    num_inference_steps=30,
    guidance_scale=2.0,
    width=768, height=1024,
).images[0]
```

**Defaults** (in `core/config.py`): `steps=30`, `guidance=2.0`, `width=768`, `height=1024`, `seed=42` (override via request).

**Category prompts** (`api/schemas.py`):

| category | prompt |
|---|---|
| `upper` | `a photo of a person wearing the upper garment` |
| `lower` | `a photo of a person wearing the lower garment` |
| `full` | `a photo of a person wearing the full outfit` |

---

## 5. Runtime policy: which model loads

`model_loader.py` reads `AI_DEVICE` (auto-detected) and `AI_MODEL`:

| Detected VRAM | Model | Precision | Slicing | Batch |
|---|---|---|---|---|
| ≥ 14 GB (T4 16 GB) | **IDM-VTON** | fp16 | attention slicing | 1 |
| 6–13 GB (RTX 2060 6 GB) | **CatVTON** | fp16 | `enable_vae_slicing()` + `empty_cache()` | 1 |
| CPU only | IDM-VTON → falls back to 2D warp | fp32 | — | 1 |

Override with `AI_MODEL=idm_vton|catvton` or `AI_MODEL=auto` (default).

The loader is a **singleton** so the model is loaded once per process (`lifespan` startup). The first request after boot has the load cost; the `/health` endpoint exposes `models_loaded` so the .NET backend can wait for warm-up.

---

## 6. The fallback: CatVTON

**CatVTON** (MIT, 2024) is a lightweight diffusion try-on model that runs at ~3–5 GB VRAM with `catvton` attention. It is less faithful than IDM-VTON on complex patterns but much lighter, which is exactly the RTX 2060 6 GB case.

Switching is a config flag; the API shape is **identical** (both take person + garment + category). The response includes `model_used` so the UI can show "standard" vs "high" quality.

---

## 7. Pre-processing and post-processing

### 7.1 Person image

- accepts jpeg/png/webp, max 12 MP
- EXIF-rotate, convert to RGB
- centre-crop to aspect 3:4, resize to 768×1024
- strip alpha if any

### 7.2 Garment image

See `docs/07_Garment_Preparation.md`. Short version: background removed → alpha mask → crop to garment bounds → resize to 768×1024.

### 7.3 Output

- resize to the original person aspect
- re-encode as PNG (lossless) or JPEG q=92 if the caller asks
- **never** persist to disk by default (see `docs/11`)

---

## 8. Quality controls

| Risk | Mitigation in code |
|---|---|
| Garment changed identity (wrong logo/pattern) | `garment_image` is passed as a separate conditioning image; a post-check compares dominant colours of input/output garment region. |
| Deformed hands / face | The default mask protects face & hands; if the result differs too much in those regions, we return it flagged `needs_review`. |
| Too-low resolution person | Reject with 422 `person_too_small` if the shorter side < 512 px. |
| Garment has a busy background | Rejected at preprocess if the alpha mask has no clear foreground (`garment_not_isolated`). |
| 30 steps too slow on RTX 2060 | `AI_STEPS` is env-driven; 20 steps is the quality floor. |

---

## 9. Ops notes (T4 / Kaggle)

- **First boot** in a Kaggle session downloads weights (5–10 min) — do it once, then the session keeps them for 9–12 h.
- **Session limit** is 12 h on Kaggle; **30 h/week** GPU quota. The runbook (`docs/04`) includes a "re-publish" cell to recover a new tunnel URL after a restart.
- **T4 memory**: fp16 + attention slicing fits with ~2 GB headroom; do not load both IDM-VTON and CatVTON at once.
- **Determinism**: seed is logged; same seed + inputs = same output, useful for regression tests.

---

## 10. Known limitations (to be honest in the report)

1. **Pose dependency** — the model expects a mostly frontal person; side profiles degrade.
2. **Layering** — `full` is one garment; combining a top *and* a bottom in one pass is not yet reliable.
3. **Hands over garment** — when hands overlap the try-on area the model may keep them; this is acceptable and typical of VTON systems.
4. **Text on garments** — small print can be slightly distorted; we do not guarantee logo fidelity.
5. **Speed** — the 3 s NFR is met only on a T4; the RTX 2060 path is explicitly a fallback.

---

## 11. Change log

| Date | Change |
|---|---|
| 2026-12-26 | Initial design: IDM-VTON primary, CatVTON fallback, job model, privacy defaults. |
