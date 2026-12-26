# 03 · AI Insights & Recommendation System

> The "thinking" layer for store owners and the ranking layer for customers.
> Covers FR-8 (personalized recommendations) and FR-17 (store analytics + group-buy suggestions).

---

## 1. Two consumers, two problems

| Consumer | Question they ask | Our answer |
|---|---|---|
| **Store owner** | "What is selling, what is being tried, what should I put on a group offer?" | `POST /api/v1/analyze` → metrics + suggestions |
| **Customer** | "What should I try next / buy next?" | `POST /api/v1/recommend` → ranked product ids + reasons |

Both are built on the **same event stream**, so the data model is defined once.

---

## 2. The event model

The .NET backend forwards anonymised events; the AI-Service never needs the user's identity.

```json
{
  "events": [
    {
      "user_id": "u_4821",
      "product_id": "p_1093",
      "store_id": "s_12",
      "type": "viewed",        // viewed | tried_on | purchased | reviewed | reacted
      "category": "upper",      // upper | lower | full | accessory
      "color": "blue",
      "size": "M",
      "ts": "2026-12-25T18:04:00Z",
      "reaction": "liked",      // only when type = reacted
      "rating": 5               // only when type = reviewed
    }
  ]
}
```

> In the MVP the .NET backend pushes events in batches (every N minutes) from its own `AnalyticsEvents` table. The AI-Service only aggregates; it never queries the main DB.

---

## 3. Store analytics (FR-17)

### 3.1 Metrics computed

| Metric | Definition |
|---|---|
| **Views** | count of `viewed` events (deduplicated per user/product/day) |
| **Try-ons** | count of `tried_on` events |
| **Purchases** | count of `purchased` events |
| **Try-on → purchase rate** | purchases / try-ons per product |
| **View → try-on rate** | try-ons / views per product |
| **Top products** | by `purchases` then `try-ons` |
| **Under-performers** | high views, low try-on or low purchase — candidates for better photos |
| **Average rating** | mean `rating` of `reviewed` events |
| **Reaction split** | liked / normal / did_not_like among `reacted` events |
| **Recommendation fit** | if a product is recommended and then purchased, count it (feedback loop) |

### 3.2 The response

```json
{
  "store_id": "s_12",
  "window": {"from": "2026-11-25", "to": "2026-12-25"},
  "metrics": {
    "views": 18240, "try_ons": 2210, "purchases": 388,
    "try_on_to_purchase_rate": 0.176,
    "view_to_try_on_rate": 0.121,
    "avg_rating": 4.3
  },
  "top_products": [{"product_id": "p_1093", "purchases": 41, "try_ons": 220}],
  "under_performers": [{"product_id": "p_1180", "views": 1900, "try_ons": 12}],
  "reaction_split": {"liked": 0.61, "normal": 0.27, "did_not_like": 0.12},
  "group_offer_suggestions": [
    {
      "product_id": "p_1093",
      "category": "upper",
      "suggested_min_buyers": 15,
      "suggested_discount_pct": 20,
      "expected_margin_ok": true,
      "confidence": 0.72,
      "basis": "high try-on→purchase rate, stable demand, low seasonality"
    }
  ]
}
```

### 3.3 Group-buy suggestion heuristic (v1)

Lightweight and explainable — no ML model needed at first:

```
for each product:
    demand      = try_ons (30d) + 2 * purchases (30d)
    conversion  = purchases / max(try_ons, 1)
    volatility  = stdev(daily_try_ons) / mean(daily_try_ons)
    score       = 0.5 * demand_rank + 0.3 * conversion_rank - 0.2 * volatility_rank
    if score > threshold and margin_ok(given cost/price):
        suggest min_buyers = clamp(round(demand / 10), 5, 50)
        suggest discount  = clamp(round(conversion * 100), 10, 35)
```

`margin_ok` needs the store's cost price — the request carries `cost_price` and `list_price`; if missing we return the suggestion with `margin_ok: null` and a note.

### 3.4 Explainability rule

Every suggestion carries a `basis` string (the signals that drove it) and a `confidence`. Store owners must be able to *disagree* with the system; black-box suggestions are rejected for the thesis schedule.

---

## 4. Customer recommendations (FR-8)

### 4.1 Signals

| Signal | Weight | Rationale |
|---|---|---|
| Try-on **liked reaction** | 3.0 | strongest intent signal |
| Purchase | 2.5 | past behaviour |
| Try-on, no reaction | 1.5 | interest |
| Review ≥ 4★ | 2.0 | validated experience |
| View | 0.5 | weak interest |
| Same category as recent interactions | +0.5 | avoid all-same feed by reserving 20 % diversity |

### 4.2 Model: content-based + co-occurrence (MVP) → hybrid later

We do **not** train a collaborative-filtering model in v1: the cold-start data does not exist yet. Instead:

1. Build a **user vector** as a weighted sum of attributes of interacted products: `category`, `colour`, `size`, `brand`, `store`, `price_bucket`.
2. Build a **product vector** with the same attribute one-hot encoding + a TF-IDF over the title/description text.
3. Score = `cosine(user_vector, product_vector)`.
4. **Re-rank** with a small additive term from the item's recent **reaction score** (liked ratio across users) to surface what people actually enjoy.

Cold start (no history): fall back to popularity within the chosen store/category, then recent highly-liked items.

### 4.3 Outfit matching

"Virtual outfit matching" (description doc) = recommend a **complementary** category:

| User is looking at | Suggest |
|---|---|
| `upper` | `lower` in a compatible colour family (neutral / complementary), same size |
| `lower` | `upper` |
| `full` | accessories only (out of scope v1) |

Compatibility rule: colour distance in LAB space < threshold OR one item is neutral (black/white/grey/beige).

### 4.4 The response

```json
{
  "user_id": "u_4821",
  "items": [
    {
      "product_id": "p_1187",
      "score": 0.812,
      "reason": "Similar to items you liked",
      "outfit_with": ["p_0904"]
    }
  ],
  "strategy": "content_based+reaction_rerank",
  "cold_start": false
}
```

`reason` is a human-readable string — the UI shows it under the suggestion chip ("Based on your try-ons", "Popular in this store").

---

## 5. Feedback loop

```
recommend() → user tries on → reaction classified (liked/normal/did_not_like)
                                 │
                                 ▼
                        events(type="reacted")
                                 │
                                 ▼
                    reaction score per product updated
                                 │
                                 ▼
              next recommend() uses the new score
```

No training run is required for the loop to work — it is an online score update.

---

## 6. Privacy interlock

- `user_id` is opaque (whatever the .NET backend sends).
- The AI-Service does **not** store raw images in analytics, only event metadata.
- Reaction types are aggregated; the store owner sees counts, never per-user reactions.

---

## 7. Performance

| Endpoint | Budget |
|---|---|
| `POST /api/v1/analyze` | < 300 ms for 100k events (pandas-free, pure Python aggregation) |
| `POST /api/v1/recommend` | < 80 ms for 50 candidate items |

These are covered by `tests/perf/test_budgets.py` and reported in `docs/13_Performance_Budget.md`.

---

## 8. Evaluation plan

| Test | Method | Pass criterion |
|---|---|---|
| Ranking sanity | synthetic 200-user × 50-item history with hidden ground truth | recommendation hit-rate@5 ≥ 0.45 |
| Explanation | inspect generated `reason` | every item has non-empty reason |
| Analytics correctness | hand-computed fixture | exact match on counts and rates |
| Suggestion sanity | fixture where best product is obvious | suggested product is the obvious one |

---

## 9. Open items

- [ ] Hybrid collaborative filtering once ≥ 1000 users exist (roadmap phase 4).
- [ ] Real-time event push via webhook instead of batch (phase 3).
- [ ] Seasonality features (month, weather) — nice-to-have.
