# 08 · Size Recommendation

> FR-3 — *"recommend the best-fitting size for each product based on the customer's measurements and the product's size chart."*
> Pure, deterministic, explainable, sub-50 ms. No ML model required for v1 (and none is better here: a wrong size is a trust problem, not a ranking problem).

---

## 1. Inputs

### Customer measurements (saved in profile, editable)

| Field | Unit | How measured |
|---|---|---|
| `height_cm` | cm | required |
| `weight_kg` | kg | required |
| `chest_cm` | cm | optional (tape around fullest part) |
| `waist_cm` | cm | optional |
| `hip_cm` | cm | optional |
| `shoulder_cm` | cm | optional |
| `inseam_cm` | cm | optional (for `lower`) |
| `preferred_fit` | `slim` \| `regular` \| `loose` | default `regular` |
| `gender` | `male` \| `female` \| `unspecified` | optional — used only when the chart has gendered rows |

If the user only knows height + weight, the engine **estimates** the missing circumferences (see §4) and marks `confidence: medium`.

### Product size chart (provided by the store owner)

```json
{
  "unit": "cm",
  "rows": [
    {"size": "S",  "chest_min": 86, "chest_max": 92,  "waist_min": 70, "waist_max": 76},
    {"size": "M",  "chest_min": 92, "chest_max": 98,  "waist_min": 76, "waist_max": 82},
    {"size": "L",  "chest_min": 98, "chest_max": 104, "waist_min": 82, "waist_max": 88},
    {"size": "XL", "chest_min": 104, "chest_max": 112, "waist_min": 88, "waist_max": 96}
  ],
  "garment_type": "top",      // top | bottom | dress
  "fit": "regular"            // how the garment is cut: slim | regular | loose
}
```

Charts may be in `in` or `cm`; `unit` is required and converted to cm internally.

---

## 2. Algorithm (v1)

### Step 1 — Build the customer's measurement vector

```
M = { chest, waist, hip, shoulder, inseam }   (cm)
   – measured values when present
   – otherwise estimated from height & weight (§4)
```

### Step 2 — Fit a linear model per chart row (priority rule)

For every row `r` and every **relevant** measurement `m` for the garment type:

| Garment | Relevant channels |
|---|---|
| `top` | chest (weight 1.0), shoulder (0.5), waist (0.3) |
| `bottom` | waist (1.0), hip (0.9), inseam (0.4) |
| `dress` | chest (1.0), waist (0.8), hip (0.7) |

Score of row `r`:

```
score(r) = Σ_m w_m · d(m, [r.min, r.max])
```

where `d` is **0 inside the range**, and the positive distance outside (in cm). Lower score = better fit.

### Step 3 — Preferred fit adjustment

The customer can say they like a `loose` garment: then the target range is shifted by −1 cm (i.e. the garment is allowed to be one size up). `slim` shifts +1 cm.

### Step 4 — Pick

- Best = `argmin score(r)`.
- Tie → smaller size (safer: slightly tight vs swimming).
- **Confidence**:
  - `high` — best score 0 and the runner-up is ≥ 2 cm worse;
  - `medium` — best score ≤ 2 cm, or one or more measurements estimated;
  - `low` — best score > 4 cm (the chart may not fit this body type) → also return the runner-up.

### Step 5 — Explain

Response includes a `reason` string and the per-channel distances:

```json
{
  "size": "M",
  "confidence": "high",
  "runner_up": "L",
  "reason": "Your chest 96 cm sits in M's 92–98 range; waist 79 cm is 3 cm outside M but closer to M than L.",
  "details": {
    "chest":   {"value": 96, "range": [92, 98], "distance": 0},
    "waist":   {"value": 79, "range": [76, 82], "distance": 0},
    "shoulder":{"value": 44, "range": [43, 46], "distance": 0, "estimated": false}
  }
}
```

---

## 3. Why not kNN / ML?

- **Data**: no labelled dataset of "this person bought size M and kept it" exists at launch.
- **Trust**: the reason string is the product. A model cannot explain *why* M.
- **Determinism**: unit tests are exact.
- The moment real return data exists (bought size − returned = true fit), the roadmap adds logistic regression on top of the same features (v2, `docs/16`).

---

## 4. Estimating missing measurements

Used only when the user did not provide the tape measurement. Standard anthropometric approximations (cm):

```
male:   chest ≈ 0.50 · weight + 0.25 · height − 20
female: chest ≈ 0.55 · weight + 0.20 · height − 40
waist ≈ chest − 12 (male) / chest − 16 (female)
hip   ≈ chest + 2  (male) / chest + 4 (female)
shoulder ≈ 0.26 · height (male) / 0.24 · height (female)
```

These are **coarse** — the response marks `estimated: true` and the UI nudges the customer to enter real measurements. Never use an estimate silently: the reason string says "based on your height and weight (add your measurements for a better fit)".

---

## 5. Edge cases

| Case | Behaviour |
|---|---|
| Chart has ranges as single points (`min == max`) | treated as ±1 cm |
| Customer's measurement is way out of all ranges | `confidence: low`, recommend closest, suggest "size up" when `score > 6` |
| Chart rows overlap | pick the one with the smallest *range width* (tighter definition) on tie |
| Missing `unit` | reject with 422 `chart_unit_missing` |
| Empty chart | 422 `chart_empty` |
| Gendered chart, customer gender unspecified | evaluate the `unisex` rows; if none, return `confidence: low` with both options |

---

## 6. API

`POST /api/v1/size/recommend`

```json
{
  "customer": {
    "height_cm": 176, "weight_kg": 74,
    "chest_cm": 96, "waist_cm": 79, "hip_cm": 98,
    "preferred_fit": "regular", "gender": "male"
  },
  "size_chart": { "...": "as in §1" },
  "garment_type": "top"
}
```

Response: as in §2 step 5 + `inference_time_ms`.

---

## 7. Tests

| Fixture | Expectation |
|---|---|
| exact match middle of M | `size: M, confidence: high` |
| boundary 98.0 on M/L | `size: L` (min-1 rule: inclusive upper bound belongs to M → to test the tie we use score equality) |
| waist 90 vs chest 96 | picks the row minimising weighted distance |
| height+weight only | estimates used, `confidence ≤ medium`, `estimated: true` in details |
| chart in inches | converted, same answer as cm fixture |
| low confidence case | returns `runner_up`, size non-null |

Benchmark: `< 1 ms` for a 10-row chart (target < 50 ms including HTTP).

---

## 8. Where it integrates

- Product page "**Find my size**" chip → `POST /api/v1/size/recommend`.
- Try-on controls pre-select the recommended size.
- Store owner product form validates that the chart has required channels for the garment type.
