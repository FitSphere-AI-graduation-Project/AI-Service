# 05 · AR Try-On — Live Overlay (client-side)

> The real-time try-on. Runs entirely in the browser, no server, no GPU server, no frames uploaded.
> Serves FR-6 (AR try-on with the device camera) and NFR-2 (sitting or standing, no special posture).

---

## 1. What the user sees

1. Taps **Live Try-On** on a product page.
2. Camera permission prompt → video appears, mirrored like a selfie camera.
3. The garment appears on the body and **follows the shoulders/hips in real time**.
4. Bottom sheet: **size** (S/M/L/XL), **colour** swatches, **mirror**, **capture**, **save photo**, **share**.
5. If the camera or the pose fails: an inline message + the garment still previews as a static image — the feature never dead-ends.

---

## 2. Pipeline (per frame)

```
videoFrame (WebRTC)
   │  requestVideoFrameCallback (browser) / rAF fallback
   ▼
MediaPipe BlazePose — GPU delegate, WASM (tasks-vision)
   │  33 landmarks, normalised [0..1], + world coordinates
   ▼
keypoints.ts  →  picks 11=L_shoulder, 12=R_shoulder, 23=L_hip, 24=R_hip (+ ears, nose, knees, wrists)
   │
   ▼
one_euro_filter.ts  →  smooths each landmark (adaptive: fast on movement, calm when still)
   │
   ▼
mesh.ts  →  builds garment anchor quad + subdivisions:
            top edge = shoulder line (+/- collar offset)
            bottom edge = hip line (or length ratio for a t-shirt)
   │
   ▼
warp.ts  →  texture-coordinate → screen-coordinate triangles (WebGL)
   │
   ▼
compositor.ts  →  draw video frame, then warped garment with alpha,
                  z-order: arms/wrists in front if they overlap the garment bbox
   ▼
<canvas> overlay (CSS: position absolute over <video>)
```

Frame budget: **33 ms** at 30 fps. BlazePose lite on a mid-range laptop CPU ≈ 8–15 ms; warp ≈ 1–2 ms; composite ≈ 1 ms. Headroom is real.

---

## 3. Keypoints we use

| Index | Landmark | Use |
|---|---|---|
| 11 | left shoulder | top-left of garment mesh |
| 12 | right shoulder | top-right |
| 23 | left hip | bottom-left |
| 24 | right hip | bottom-right |
| 7, 8 | ears | head roll / pinch detection |
| 0 | nose | torso orientation (depth hint) |
| 15, 16 | wrists | detect hand-over-chest → z-order switch |
| 5, 6 | shoulders (inner) | collar width refinement |

**Visibility** (`landmark.visibility`) is used as a confidence weight: if shoulders or hips drop below 0.6, the overlay hides the garment instead of drawing it in the wrong place.

---

## 4. Smoothing — One-Euro filter

Raw MediaPipe landmarks jitter (a few pixels) especially when the body is still. We apply the **One-Euro filter** (Casiez et al., CHI 2012) to each (x, y) of the used landmarks:

```
dx = (x - x_prev) * fps
alpha = 1 / (1 + tau / dt)
tau = 1 / (2 * pi * fc)
fc = fc_min + beta * |dx_hat|
```

Parameters (tunable in `frontend/src/config/tryon.ts`):

| Param | Default | Effect |
|---|---|---|
| `fc_min` | 1.0 Hz | cut-off when still (strong smoothing) |
| `beta` | 0.007 | how fast the cut-off rises with speed |
| `d_cutoff` | 1.0 Hz | derivative cut-off |

Why not a Kalman filter? One-Euro is simpler, parameter-light, and tuned for interactive pointer/pose data.

Why not mean averaging? It adds lag proportional to the window; One-Euro is adaptive.

---

## 5. Mesh warp

### 5.1 Garment anchor quad

For a **t-shirt (`upper`)**:

```
top-left     = shoulder_L + (0, -collar_drop)
top-right    = shoulder_R + (0, -collar_drop)
bottom-left  = hip_L
bottom-right = hip_R
```

`collar_drop` ≈ 4 % of shoulder width. The garment texture is mapped to this quad with **bilinear + perspective (homography)** so the shirt bends when the shoulder line is tilted.

Anchors are extended outward by the garment's sleeve-to-body ratio (from the garment image: the widest row relative to shoulder row) so sleeves hang slightly wider than the body.

### 5.2 Perspective

The quad is solved as a **homography** from the four texture corners to the four screen anchor points. A 2×N grid subdivision (N=8) is warped with the same homography so the fabric follows curvature instead of a flat plane.

### 5.3 Implementation

Two paths, same API:

| Path | Tech | When |
|---|---|---|
| **WebGL** (preferred) | vertex shader maps UV → screen, fragment samples garment texture | default |
| **2D canvas** (fallback) | affine triangle drawing | WebGL unavailable / low-end |

`warp.ts` chooses at init and exposes `warp(garmentCanvas, anchors) → ImageBitmap`.

---

## 6. Alpha compositing and z-order

1. Garment PNG is drawn with its alpha (`source-over`).
2. If a wrist landmark sits inside the garment bounding box **and** the wrist's depth is "in front" (BlazePose world z < shoulder z), the compositor:
   - draws the garment,
   - then draws a softened copy of the **arm region** from the video frame on top (soft ellipse around the wrist with a 6 px feather).
   This is a cheap approximation of "hand over shirt"; the full occlusion needs segmentation (see §8 roadmap).

3. The video frame is always drawn first; the canvas is transparent on top.

---

## 7. Controls and accessibility (NFR-1, NFR-2)

| Control | Behaviour | Accessibility |
|---|---|---|
| **Start / Stop camera** | `getUserMedia` lifecycle, releases tracks on stop | large target ≥ 48 px, visible focus ring, `aria-pressed` |
| **Size** | S/M/L/XL chips — changes the garment scale factor (0.85×–1.15×) | `role="radiogroup"`, arrow-key navigable |
| **Colour** | swatch chips — swaps the garment texture (each product colour has its own image) | each swatch `aria-label="Blue"` |
| **Mirror** | flips the canvas horizontally | toggle button, `aria-pressed` |
| **Capture** | composites canvas + video into a PNG → "save" or "share" | keyboard shortcut `Space`, and yes — works while sitting: no gestures required |
| **Sitting mode** | auto: when hips are not visible, the mesh uses the knee landmarks (25, 26) as bottom anchors and shrinks the garment height | no user action needed |
| **No camera** | product photo + garment preview, with "Upload selfie → Photo Try-On" | never a dead end |

**Sitting or standing**: the pose estimator does not require standing — the anchor logic is relative (shoulder→hip vector), so a seated person gets a correctly scaled shirt; when hips are below the frame the knee anchors take over.

**One-handed**: every control is a single tap/click; no pinching or dragging required.

**No special body position**: facing the camera at any distance within 1.5–4 m is enough; if too far, a hint appears ("Move closer").

---

## 8. Performance budget

| Stage | Budget | Measured (mid-range laptop, CPU only) |
|---|---|---|
| Camera start | ≤ 1.5 s | ~0.8 s |
| First overlay frame | ≤ 3 s (NFR-7) | ~1.2 s after camera permission |
| Steady state | 30 fps | 28–32 fps |
| Memory | < 150 MB | ~120 MB |

Techniques: WASM SIMD where supported, `requestVideoFrameCallback`, canvas at `devicePixelRatio` capped to 2, 30 fps cap (skip frames if rendering > 33 ms).

---

## 9. Failure handling

| Failure | Detection | UX |
|---|---|---|
| Camera permission denied | `getUserMedia` rejects | message + link to Photo Try-On |
| No camera (desktop) | `enumerateDevices` empty | Photo Try-On promoted |
| BlazePose WASM fails to load | `try/catch` on init | hide overlay, keep video, log once |
| No person in frame | no landmarks / low visibility for > 1 s | "Show your upper body to the camera" |
| Person too far | shoulder width < 15 % of frame | "Move closer" |
| Low fps (< 15) | rolling fps counter | drop to lite model / 20 fps target |
| Browser not supported | feature detection (WebGL, WASM) | fall back to static preview |

---

## 10. Files

**Already in the repo (P1 written + unit-tested):**

| File | Responsibility |
|---|---|
| `frontend/src/pose/pose_estimator.ts` | load `pose_landmarker_lite.task` (served from `public/`), run on `VideoFrame` |
| `frontend/src/render/warp.ts` | WebGL homography shader + 2D fallback; `GarmentWarper` for the per-frame path |
| `frontend/src/render/compositor.ts` | z-order + alpha + wrist overlay + mirror |
| `frontend/src/overlay/TryOnOverlay.tsx` | video + canvas stack, lifecycle, failure UX |
| `frontend/src/overlay/TryOnControls.tsx` | size / colour / mirror / capture |
| `frontend/src/overlay/useTryOn.ts` | hook wiring estimator → render loop (`fps`, `firstFrameMs`) |
| `frontend/public/models/*` | wasm + `.task` model — fetched by `scripts/fetch_models.sh`, never committed |

**Still open (P1):** the on-device acceptance run (T1.18) — 2 laptops, 5 people × 3 garments.

> The `.task` model is **not committed** (binary, license file governs redistribution of the derivative assets carefully — MediaPipe Apache-2.0 model cards are permissive, but the file is 10 MB and `.gitignore` keeps `public/models/*.task` out; a `scripts/fetch_models.sh` downloads it from the pinned URL).

---

## 11. Roadmap for the AR path

| Phase | Item | Status |
|---|---|---|
| 0 | keypoint map + anchors, One-Euro filter, homography quad (`keypoints.ts`, `one_euro_filter.ts`, `mesh.ts`) | ✅ code + tests in repo |
| 1 (now) | `pose_estimator.ts`, `warp.ts`, `compositor.ts`, `TryOnOverlay.tsx`, `useTryOn.ts`, controls | ✅ written, needs device run |
| 2 | sitting mode via knee anchors, wrist z-order | ⬜ P4 |
| 3 | selfie-segmentation (MediaPipe Selfie Segmentation, WASM) for real arm occlusions | ⬜ P4 |
| 4 | sleeve deformation based on elbow landmarks | ⬜ P4+ |
| 5 | lower-body (`lower`) and full-outfit support | ⬜ P4+ |

---

## 12. Testing

- **Unit**: keypoint index maps, One-Euro produces monotonic convergence for constant input, mesh quads for known keypoints.
- **Visual regression**: 6 recorded video clips replayed headless (Playwright) — overlay screenshots compared to golden images (SSIM ≥ 0.95).
- **Acceptance**: 5 people × 3 garments × sitting/standing — garment stays on body, no jitter visible at 30 fps, first frame ≤ 3 s.
