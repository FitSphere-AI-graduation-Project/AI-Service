# 09 · Recommendations

> FR-8 — *"personalized product and outfit recommendations based on user activity and try-on reactions."*
> The customer-facing ranking engine. (Store analytics live in `docs/03`.)

---

## 1. What it recommends

| Output | Where it appears |
|---|---|
| **Product list** (ranked ids + reasons) | Home "For you", product page "You may also like" |
| **Outfit pair** (`outfit_with`) | "Complete the look" under a product |
| **Similar items** | "More like this" |

Every item carries a **reason** string, because the UI shows it and because explainability is an acceptance criterion in the thesis demo.

---

## 2. Signals and weights

| Signal | Weight | Notes |
|---|---|---|
| `reacted: liked` | 3.0 | from facial reaction analysis (`docs/10`) |
| `purchased` | 2.5 | strongest behavioural endorsement |
| `reviewed ≥ 4★` | 2.0 | validated by the customer |
| `tried_on` (no reaction) | 1.5 | interest |
| `viewed` | 0.5 | weak |
| `reacted: did_not_like` | −2.0 | explicit negative |
| recency decay | `0.5 ^ (age_days / 30)` | last month matters most |

Weights live in `backend/app/services/recommender/config.py` and are unit-tested.

---

## 3. Features

Products are described by a sparse feature vector:

| Feature family | Encoding |
|---|---|
| `category` | one-hot (`upper`, `lower`, `full`, `accessory`) |
| `colour` | one-hot over 12 named colours + LAB proximity |
| `size` | one-hot (S..XXL) |
| `brand` | one-hot |
| `store_id` | one-hot |
| `price_bucket` | 6 log-spaced buckets |
| `text` | TF-IDF over title + description (IDF computed over the catalog snapshot) |

**User vector** = weighted sum of the feature vectors of the items they interacted with (weights from §2).

---

## 4. Ranking

```
score(u, i) = cosine(user_vec, item_vec)
            + 0.30 · liked_ratio(i)
            + 0.15 · log1p(purchases_30d(i))
            − 0.05 · already_seen_streak(i)
```

- `liked_ratio(i)` = liked reactions / all reactions for the item (0 if none).
- `already_seen_streak` grows when the same item keeps being shown without interaction — avoids a stuck "For you".
- **Diversity**: reserve 20 % of the list for items from categories/brands not yet in the top results, so a user who likes blue shirts still sees something else.

### Cold start

No history → popularity within the category the user is browsing; if even that is empty → global top-rated (rating × log(purchases)).

---

## 5. Outfit pairing

When the user is looking at an item `i`:

| `i.category` | Candidate categories | Colour rule |
|---|---|---|
| `upper` | `lower` | neutral (black/white/grey/beige/navy) or ΔE(LAB) < 40 |
| `lower` | `upper` | same |
| `full` | — | no pair in v1 |

Pair score = colour compatibility × 0.6 + store purchase co-occurrence × 0.3 + rating × 0.1.

---

## 6. API

`POST /api/v1/recommend`

```json
{
  "user_id": "u_4821",
  "context": {"category": "upper", "store_id": "s_12", "limit": 10},
  "history": [
    {"product_id": "p_1093", "category": "upper", "color": "blue", "brand": "b7",
     "store_id": "s_12", "price": 299, "type": "reacted", "reaction": "liked", "age_days": 2},
    {"product_id": "p_0701", "category": "upper", "color": "blue", "brand": "b7",
     "store_id": "s_12", "price": 249, "type": "viewed", "age_days": 5}
  ],
  "candidates": ["p_1187", "p_0904", "p_2201"]
}
```

Response:

```json
{
  "items": [
    {"product_id": "p_1187", "score": 0.81, "reason": "Similar to items you liked", "outfit_with": ["p_0904"]},
    {"product_id": "p_0904", "score": 0.62, "reason": "Popular in this store"}
  ],
  "strategy": "content_based+reaction_rerank",
  "cold_start": false,
  "inference_time_ms": 12
}
```

`candidates` is optional — when omitted, the service ranks *all* items the caller listed in its catalog snapshot (see §7). When given, only those are ranked (bounded work, < 80 ms).

---

## 7. Catalog snapshot

The AI-Service does not read SQL Server. The .NET backend sends a **catalog snapshot** (id, title, description, category, colour, brand, store, price, rating) once per session/batch to `PUT /api/v1/catalog/snapshot`; it is cached in memory (and on disk in `outputs/catalog.json`, which is git-ignored). If no snapshot exists, `recommend` only works with `candidates` and the history features.

---

## 8. Evaluation

| Test | Method | Pass |
|---|---|---|
| Hit-rate@5 | synthetic: 200 users, 50 items, latent 2-cluster preference | ≥ 0.45 |
| Reaction influence | flip a `reacted: liked` to `did_not_like` | item drops out of top-5 |
| Diversity | all-blue history | at least 1 non-blue item in top-10 (diversity slot) |
| Determinism | same input twice | identical output |
| Latency | 50 candidates | < 80 ms p95 |

---

## 9. Roadmap

| Phase | Item |
|---|---|
| 1 | content-based + reaction re-rank (this doc) |
| 2 | outfit pairing with LAB colour |
| 3 | item-item co-occurrence from purchase baskets |
| 4 | hybrid collaborative filtering when ≥ 1000 users |
| 5 | session-based sequence model (optional research) |
