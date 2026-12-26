# 10 · Facial Reaction Analysis

> FR-7 — *"analyze the customer's facial expression during the virtual try-on to classify their reaction as liked, normal, or did not like, and use it to improve product recommendations."*

---

## 1. What it does

While the customer is in Live Try-On (Mode A), we sample the face and produce a **reaction label** for the try-on session:

| Label | Meaning | UI |
|---|---|---|
| `liked` | positive expression held for a short window | 💜 "You seem to like this!" + feeds recommendations |
| `normal` | neutral — the default | nothing shown (no pressure) |
| `did_not_like` | negative expression held | "Not for you?" + lowers that item in recommendations |

The label is an **aggregate over a session window**, not a frame classification — a single blink is not a "did not like".

---

## 2. Consent & privacy first

- The feature is **opt-in**: the try-on screen shows a toggle *"Detect my reaction (on-device only)"*.
- Processing is **100 % in the browser** (MediaPipe FaceLandmarker WASM). No frame, no landmark, no embedding is uploaded.
- Only the **final label** (one of 3 strings) is sent, together with the product id, as a `reacted` event (see `docs/03` §2).
- The UI states: *"Reaction analysis runs on your device. Nothing is uploaded."*
- Turning it off at any time removes the toggle and stops events.

This is what makes FR-7 compatible with NFR-4 (camera and face safety).

---

## 3. The signal

**MediaPipe FaceLandmarker** (478 landmarks, WASM, ~5 ms/frame) gives us blendshape scores (52 ARKit-style coefficients). The ones that matter:

| Blendshape | Interpretation |
|---|---|
| `mouthSmileLeft` + `mouthSmileRight` | smile → positive |
| `cheekSquintLeft` + `cheekSquintRight` | genuine smile → stronger positive |
| `mouthFrownLeft` + `mouthFrownRight` | frown → negative |
| `browDownLeft` + `browDownRight` | furrowed brows → negative |
| `mouthUpperUpLeft/Right`, `noseSneer` | disgust/scepticism → negative |
| `jawOpen` | surprise (neutral-ish, ignored alone) |
| `eyeBlink*` | ignored (noise) |

### Scoring

```
pos = 0.55·(smileL+smileR)/2 + 0.25·(cheekSquintL+cheekSquintR)/2
neg = 0.45·(frownL+frownR)/2  + 0.35·(browDownL+browDownR)/2 + 0.20·(sneer or mouthUpperUp)
raw = pos − neg
```

Smooth `raw` with an exponential moving average (α = 0.2 over ~3 s) to reject blinks and micro-expressions.

### Decision (hysteresis, to avoid flicker)

```
liked          if ema(raw) ≥ +0.25  for ≥ 1.5 s
did_not_like   if ema(raw) ≤ −0.25  for ≥ 1.5 s
normal         otherwise
```

A session label is the **majority** of the window labels in the last 10 s, with a minimum of 2 s of valid face data; otherwise `normal`.

---

## 4. Pipeline

```
FaceLandmarker WASM (video frame)
   │  478 landmarks + 52 blendshapes
   ▼
reaction_scorer.ts  → pos, neg, raw
   │
   ▼
EmaFilter + hysteresis  → per-window label
   │
   ▼
ReactionAggregator (10 s sliding window)  → session label
   │
   ▼
POST /api/v1/events  { type: "reacted", reaction: "liked", product_id }
```

The aggregator only emits when the label changes or the session ends.

---

## 5. API

`POST /api/v1/events` (batched, same shape as the analytics event, §2 of `docs/03`):

```json
{
  "events": [
    {"user_id": "u_4821", "product_id": "p_1093", "type": "reacted",
     "reaction": "liked", "ts": "2026-12-26T20:15:00Z"}
  ]
}
```

No frames. No timestamps finer than seconds. No face data.

---

## 6. Accuracy expectations (and honesty)

We cannot claim the same accuracy as a trained SER model. This is a **heuristic over blendshapes**, tuned for the try-on context:

| Test | Expectation |
|---|---|
| 5 people × (smile, neutral, frown) recorded clips | ≥ 75 % agreement with human labels |
| Blink / talking | does not flip the label (EMA + hysteresis) |
| Glasses, partial occlusion | continues but confidence is lower |

The UI never says "the system knows what you think". It says "You seem to like this!" — a suggestion the customer can ignore.

If the thesis needs stronger evidence, the roadmap adds a small MobileFaceNet/SER classifier trained on a public dataset (FER2013-like) — only if accuracy measurement shows the heuristic is not enough.

---

## 7. Failure & fallback

| Failure | Behaviour |
|---|---|
| FaceLandmarker WASM fails to load | toggle hidden, everything else works |
| No face visible | `normal` (no event) |
| Too dark / blurry | `normal` |
| User turns off | stop; no further events |

---

## 8. Files

| File | Responsibility |
|---|---|
| `frontend/src/pose/face_landmarker.ts` | loader + run |
| `frontend/src/pose/reaction_scorer.ts` | pos/neg/raw computation |
| `frontend/src/filters/ema.ts` | EMA + hysteresis |
| `frontend/src/overlay/useReaction.ts` | aggregator + event emit |
| `backend/app/services/emotion/classifier.py` | server-side validation of the label + aggregation (optional server re-check, no image) |

`backend/app/services/emotion/classifier.py` exists so the same scoring logic can be unit tested in Python and reused if we later move to a server-side model.

---

## 9. Tests

| Test | What |
|---|---|
| `test_reaction_scorer.py` | known blendshape vectors → expected label |
| `test_hysteresis.py` | alternating smile/frown every 0.5 s → no flicker |
| `test_privacy.py` | payload never contains pixels/landmarks |
| Visual acceptance | smile clip → `liked`; neutral clip → `normal`; frown clip → `did_not_like` |

---

## 10. Open questions

- [ ] Should the reaction also appear as a small badge on saved photos? (nice-to-have)
- [ ] Do we need a per-user calibration (user's neutral baseline)? — phase 2.
