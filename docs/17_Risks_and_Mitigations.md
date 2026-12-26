# 17 · Risks and Mitigations (AI-specific)

> The project risk register (`Documents/FitSphere AI Risk Analysis v2.pdf`) lists 16 risks. This document zooms into the ones that touch the AI-Service and adds AI-specific ones. Format and scoring match the project register: **Risk score = Probability × Impact (1–5)**.

---

## 1. Project risks that land on this repo

| ID | Project risk | Score | What the AI-Service does about it |
|---|---|---|---|
| R01 | Inaccurate AI size recommendations | 16 | Deterministic, explainable rule engine with `confidence`; estimates flagged; 30-case manual validation (`docs/08`, `docs/14`) |
| R02 | Incomplete product data | 12 | Garment quality gates; recommendation falls back to popularity when features are missing (`docs/07`, `docs/09`) |
| R03 | AR try-on fails on some devices | 12 | Feature detection + graceful degradation to static preview / Photo Try-On; failure matrix (`docs/05` §9) |
| R04 | Unrealistic virtual garments | 12 | Photo path uses IDM-VTON (photorealistic); UI labels AR as "live preview" and maintains realistic expectations |
| R05 | Unauthorized access exposes photos | 15 | Internal key, rate limit, `retain=false` default, log hygiene, automated privacy tests (`docs/11`) |
| R10 | Slow AI/AR processing interrupts service | 16 | Client-side AR (no server), async job API, timeouts, retry, degraded mode (`docs/13`, `docs/06`) |
| R15 | Integration delays delivery | 20 | Contract-first docs, stub model for early integration, OpenAPI diff in CI, phased roadmap (`docs/16`) |

---

## 2. AI-specific risks (new)

| ID | Risk | P | I | Score | Mitigation |
|---|---|---|---|---|---|
| A01 | Kaggle quota exhausted / session dies mid-demo | 4 | 3 | 12 | RTX 2060 CatVTON fallback; resume runbook (`docs/04` §5); keep weights cached dataset; demo script has fallback path |
| A02 | Diffusion model produces a garment that differs from the product (colour/logo drift) | 3 | 4 | 12 | Pass original garment as conditioning; colour post-check; flag `needs_review`; show original product image beside the result |
| A03 | Model licence (CC-BY-NC-SA) misused commercially | 2 | 4 | 8 | Documented academic-only use; attribution in thesis; weights never committed |
| A04 | Tunnel URL leaks publicly | 2 | 3 | 6 | Internal key on every endpoint, rate limit, no PII in result URLs |
| A05 | One-Euro filter too smooth → overlay lags / too jittery | 3 | 2 | 6 | Parameters in config, tuned in acceptance, fps instrumentation |
| A06 | Reaction classifier mislabels (user smiling at notifications) | 3 | 2 | 6 | Aggregate window, hysteresis, opt-in, "seems" wording, never blocks the user |
| A07 | RTX 2060 OOM during CatVTON | 3 | 3 | 9 | VRAM policy in `model_loader`, one job at a time, `empty_cache()`, OOM retry once |
| A08 | Tensor mismatch after `diffusers` upgrade (API churn) | 3 | 2 | 6 | pinned `requirements.txt`, stub tests in CI, smoke GPU test before each demo |
| A09 | Cold start: recommender has no data at launch | 4 | 2 | 8 | Cold-start strategy (popularity within category), documented |
| A10 | Browser feature unsupported (no WebGL / old Safari) | 3 | 2 | 6 | 2D canvas fallback, feature detection, "use Photo Try-On" |
| A11 | Large base64 payloads overwhelm the tunnel | 3 | 2 | 6 | Client downscales selfie to 1024 px; server 12 MB cap; JSON streamed |
| A12 | Laptop C: disk full blocks weights / caches | 3 | 3 | 9 | `HF_HOME` forced to D:; downloader refuses C: with < 20 GB free |
| A13 | Personal data lingering in `outputs/` after debug run | 2 | 3 | 6 | `.gitignore` outputs; cleanup job; privacy test; never commit outputs |

---

## 3. Review cadence

- Review this table at each phase exit (P0…P5) and after any demo failure.
- Each row gets an owner in the thesis appendix.
- Mitigation done ≠ risk closed: verify with evidence (test names listed in `docs/14`).
