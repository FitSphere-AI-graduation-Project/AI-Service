# 14 · Testing and Quality

> What we test, how, and the gates that must pass before `main` moves.

---

## 1. Test pyramid (this repo)

| Layer | Tool | What |
|---|---|---|
| **Unit (Python)** | pytest | size engine, recommender scoring, garment gates, reaction scorer, One-Euro (pure logic re-implemented for parity), config parsing |
| **Contract** | pytest + pydantic models | every request/response in `docs/12` round-trips |
| **API integration** | FastAPI TestClient + fake model backend | job lifecycle, validation codes, auth, rate limit, privacy (`outputs/` stays empty) |
| **Unit (TS)** | vitest | keypoints, One-Euro filter, mesh anchors, reaction scorer |
| **Visual regression** | Playwright (optional, `frontend/e2e`) | overlay screenshots vs golden images, SSIM ≥ 0.95 |
| **Manual acceptance** | checklist §4 | 5 people × 3 garments, sitting/standing |
| **Performance** | benchmark script + asserts | budgets in `docs/13` |

The real GPU model is **not** part of CI (no GPU on GitHub runners). CI uses a **stub model** (`AI_MODEL=stub`) that returns a deterministic placeholder image after the same validation pipeline. GPU quality is verified on Kaggle / laptop with the checklist §4.

---

## 2. Running tests

```bash
# backend
cd backend
pip install -e ".[dev]"
pytest -q                       # unit + contract + api (stub model)
pytest -m "not slow" -q         # fast subset

# frontend
cd frontend
npm ci
npm run test -- --run           # vitest
npm run lint

# performance (server running)
cd backend
python scripts/benchmark.py --url http://localhost:8000 --n 20
```

---

## 3. CI (`.github/workflows/ci.yml`)

On every push and PR:

1. **backend-lint** — `ruff check`, `ruff format --check`
2. **backend-test** — `pytest -q` with `AI_MODEL=stub`
3. **openapi-diff** — generate spec, compare with `docs/openapi_v1.json`; fail if changed without updating the doc
4. **frontend-lint** — `eslint` + `tsc --noEmit`
5. **frontend-test** — `vitest run`
6. **log-scan** — run a request with a sentinel payload, assert it never appears in logs

Required checks on `main`: backend-test, frontend-test, backend-lint, frontend-lint. PR template has a "API contract updated?" checkbox.

---

## 4. Manual acceptance checklist (defence demo)

### AR Live
- [ ] Camera opens in ≤ 1.5 s; first overlay frame ≤ 3 s
- [ ] Overlay stays on the body while the person moves; no visible jitter at 30 fps
- [ ] Size chips scale the garment; colour chips change the texture
- [ ] Sitting: garment still sits on the shoulders (sitting mode)
- [ ] Mirror toggle works; capture → save produces a PNG
- [ ] Permission denied → message + Photo Try-On link, no crash
- [ ] DevTools: zero network requests during the live session

### Photo Try-On
- [ ] A selfie + garment returns a realistic try-on on T4 in ≤ 8 s
- [ ] Before/after slider renders
- [ ] Invalid inputs produce the correct 422 message in the UI
- [ ] `retain:false` → no files in `outputs/`
- [ ] Service down → UI shows retry, Live AR still works

### Size / Recommendations / Reaction
- [ ] Size recommendation matches the expected size on the 30-case test set (≥ 80 %)
- [ ] Recommendations show a reason string; liked reaction moves an item up
- [ ] Reaction toggle off → no `reacted` events; toggle on → label appears

---

## 5. Quality gates for `main`

| Gate | Threshold |
|---|---|
| Backend coverage (services) | ≥ 80 % line |
| Frontend coverage (filters/pose/render logic) | ≥ 70 % |
| Lint | zero errors |
| OpenAPI diff | no unexpected change |
| Privacy tests | all green |
| Perf tests | all green |

---

## 6. Fixtures

`samples/` contains:
- `person_01.jpg` (768×1024, synthetic/team-owned),
- `garment_shirt_blue.png`, `garment_shirt_white.png` (transparent),
- `size_chart_top.json`, `size_chart_bottom.json`,
- `events_sample.json` (analytics fixture).

All fixtures are small, license-clean, and referenced from tests by relative path.

---

## 7. Bug triage labels

`bug/ar`, `bug/photo`, `bug/size`, `bug/recs`, `bug/reaction`, `bug/privacy`, `bug/perf`, `docs`, `chore`.
A bug touching privacy or the API contract is **blocker** priority.
