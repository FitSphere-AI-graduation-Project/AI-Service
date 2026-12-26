# 07 · Garment Preparation

> Garbage in, garbage out. A virtual try-on is only as good as the garment image the store gives us. This document defines what a good garment image is, how we normalise it, and what we reject.

---

## 1. What a store uploads

Store owners upload a product photo (FR-15). In practice that photo is:

- a flat-lay or a mannequin shot,
- often with a busy background, shadows, and a model wearing it,
- sometimes a screenshot with a watermark.

The try-on pipeline needs a **clean, isolated garment**: the texture with a transparent background, no body, no hanger, no floor.

---

## 2. The garment asset spec

| Property | Requirement | Why |
|---|---|---|
| Format | PNG with alpha (or JPEG converted) | alpha is the mask |
| Background | fully transparent (alpha = 0) | otherwise the model paints the old background on the person |
| Resolution | ≥ 512 px shorter side, ≤ 2048 px | quality vs memory |
| Framing | garment fills the frame, centred, flat, front-facing | anchor alignment |
| Lighting | even, no strong shadows/cast shadows | texture fidelity |
| Text/logos | sharp | diffusion needs detail to reproduce |
| Category | declared (`upper` \| `lower` \| `full`) | prompt + anchor selection |

---

## 3. Pipeline

```
raw store image
   │  decode, EXIF-rotate, RGB
   ▼
validate (size / format / not blank / not identical to an existing asset)
   │
   ▼
background removal  ── rembg (u2net / isanet) OR Chroma-key fallback
   │
   ▼
clean alpha  ── morphology close, remove islands < 1 % area, feather 1 px
   │
   ▼
crop to foreground bbox + 5 % padding → square
   │
   ▼
resize to 768×1024 (letterboxed, transparent)
   │
   ▼
quality gates  ── foreground coverage between 8 % and 85 %; bbox not touching frame edge
   │
   ▼
store as GarmentAsset { id, category, color, png_path, mask_path, sha256 }
```

### 3.1 Background removal

| Option | Licence | When |
|---|---|---|
| **rembg** (U²-Net) | MIT (model: Apache-2.0) | default — CPU, ~0.4 s per image |
| **IS-Net** via rembg | MIT | better on people/mannequins — used when the source has a person |
| **Chroma-key** | — | fallback for product shots on a pure single-colour background (fast, deterministic) |

`preprocess.py` picks: chroma-key if the image border is a near-uniform colour (std < 8), otherwise rembg.

We do **not** use a paid background-removal API.

### 3.2 Cleanup

- Largest connected component kept; other islands (stray labels, watermarks partially separate) dropped.
- Small holes filled (closing, 3 px kernel) so the alpha mask has no pinholes.
- 1 px gaussian feather on the alpha edge → no hard halo after diffusion.

### 3.3 Quality gates

A garment asset that fails any gate is rejected with a clear message to the store owner (validation feedback on the product form):

| Gate | Rule | Error |
|---|---|---|
| Foreground coverage | 0.08 ≤ coverage ≤ 0.85 | `garment_coverage_out_of_range` |
| Edge touch | bbox must not touch the image border | `garment_touching_border` |
| Not blank | std of foreground pixels > 10 | `garment_blank` |
| Same garment twice | sha256 of the isolated PNG not seen in this store | `duplicate_garment` |
| Category match | `upper` assets must be wider than tall? — no: a long shirt is valid; instead check sleeve/hem presence is not required | — |

---

## 4. Colour variants

A product with colours `#1B3A6B` (navy) and `#FFFFFF` (white) has **one garment asset per colour** — the store uploads them. The overlay and the photo model both use the colour-specific PNG.

If only one image exists, the overlay can tint it in HSV (client-side) for **preview only**; the photo path does not recolour (diffusion would drift).

---

## 5. Category → anchor mapping

| Category | Top anchors | Bottom anchors | Used by |
|---|---|---|---|
| `upper` | shoulders 11/12 | hips 23/24 | AR + photo |
| `lower` | hips 23/24 | knees 25/26 (or ankles 27/28) | AR + photo |
| `full` | shoulders 11/12 | ankles 27/28 | photo only (v1) |

---

## 6. Where this code lives

| File | Responsibility |
|---|---|
| `backend/app/services/garment/preprocess.py` | the pipeline above |
| `backend/app/utils/images.py` | decode/resize/hash helpers |
| `backend/tests/test_garment_prep.py` | gates + determinism tests |

The same module is imported by:
- the garment upload path (store owner → asset creation),
- `tryon` (re-validate at inference time, cheap),
- the offline dataset script (`samples/` preparation).

---

## 7. Sample assets

`samples/` contains a tiny demo set (one person, two garments, one mask) used by tests and the Swagger examples. All sample files are public-domain / team-owned; no real customer images are stored in the repo.

---

## 8. FAQ

**Q: The store photo is a model wearing the shirt — can we use it?**
Not directly. Run `rembg` with the IS-Net model (people-aware) to extract the shirt; if the body/hands remain visible, ask the store for a flat-lay. The quality gate for "foreground touches border" usually catches this.

**Q: Can we auto-generate a garment image from the product description?**
No — generation hallucinates logos and textures. Out of scope.

**Q: Why 768×1024?**
That is the IDM-VTON conditioning size. Larger inputs are downscaled by the model anyway; smaller ones lose texture.
