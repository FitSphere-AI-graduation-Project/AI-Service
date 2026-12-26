"""Size and recommendation engines (docs/08, docs/09)."""
from __future__ import annotations

import math
import re
import time
from collections import Counter

from app.api.schemas import (
    CatalogItem,
    HistoryEvent,
    RecommendedItem,
    RecommendRequest,
    RecommendResponse,
    SizeChart,
    SizeChartRow,
    SizeDetail,
    SizeRecommendRequest,
    SizeRecommendResponse,
)

# ---------------------------------------------------------------- size (docs/08 §2)
CHANNEL_WEIGHTS: dict[str, dict[str, float]] = {
    "top": {"chest": 1.0, "shoulder": 0.5, "waist": 0.3},
    "bottom": {"waist": 1.0, "hip": 0.9, "inseam": 0.4},
    "dress": {"chest": 1.0, "waist": 0.8, "hip": 0.7},
}
FIT_SHIFT_CM = {"slim": 1.0, "regular": 0.0, "loose": -1.0}


def _to_cm(value: float | None, unit: str) -> float | None:
    if value is None:
        return None
    return value * 2.54 if unit == "in" else value


def _estimates(customer) -> dict[str, tuple[float, bool]]:
    """Measured values when present, otherwise height/weight approximations."""
    h, w = customer.height_cm, customer.weight_kg
    male = customer.gender == "male"
    female = customer.gender == "female"
    if male or not female:
        chest = 0.50 * w + 0.25 * h - 20
        waist = chest - 12
        hip = chest + 2
        shoulder = 0.26 * h
    else:
        chest = 0.55 * w + 0.20 * h - 40
        waist = chest - 16
        hip = chest + 4
        shoulder = 0.24 * h
    measured = {"chest": customer.chest_cm, "waist": customer.waist_cm, "hip": customer.hip_cm,
                "shoulder": customer.shoulder_cm, "inseam": customer.inseam_cm}
    est = {"chest": chest, "waist": waist, "hip": hip, "shoulder": shoulder, "inseam": 0.45 * h}
    return {k: ((v, False) if v is not None else (est[k], True)) for k, v in measured.items()}


def _range_of(row: SizeChartRow, channel: str, unit: str) -> tuple[float, float] | None:
    lo = _to_cm(getattr(row, f"{channel}_min", None), unit)
    hi = _to_cm(getattr(row, f"{channel}_max", None), unit)
    if lo is None and hi is None:
        return None
    lo = hi if lo is None else lo
    hi = lo if hi is None else hi
    if lo > hi:
        lo, hi = hi, lo
    if lo == hi:
        lo, hi = lo - 1.0, hi + 1.0
    return lo, hi


def _distance(v: float, lo: float, hi: float) -> float:
    return lo - v if v < lo else (v - hi if v > hi else 0.0)


def recommend_size(req: SizeRecommendRequest) -> SizeRecommendResponse:
    t0 = time.perf_counter()
    chart: SizeChart = req.size_chart
    if not chart.rows:
        raise ValueError("chart_empty")
    if not chart.unit:
        raise ValueError("chart_unit_missing")

    values = _estimates(req.customer)
    weights = CHANNEL_WEIGHTS[chart.garment_type]
    shift = FIT_SHIFT_CM.get(req.customer.preferred_fit, 0.0)

    scored: list[tuple[float, float, SizeChartRow]] = []
    for row in chart.rows:
        total, width = 0.0, 0.0
        for ch, w in weights.items():
            rng = _range_of(row, ch, chart.unit)
            if rng is None:
                continue
            total += w * _distance(values[ch][0] + shift, rng[0], rng[1])
            width += rng[1] - rng[0]
        scored.append((round(total, 4), width, row))
    if not scored:
        raise ValueError("chart_empty")

    scored.sort(key=lambda s: (s[0], s[1]))  # best score, then tighter range
    best_score, _, best = scored[0]
    runner = scored[1] if len(scored) > 1 else None

    if best_score == 0.0 and (runner is None or runner[0] >= 2.0):
        confidence = "high"
    elif best_score <= 2.0:
        confidence = "medium"
    else:
        confidence = "low"
    estimated_any = any(values[ch][1] for ch in weights)
    if confidence == "high" and (estimated_any or best_score > 0.0):
        confidence = "medium"

    details: dict[str, SizeDetail] = {}
    for ch in weights:
        rng = _range_of(best, ch, chart.unit)
        if rng is None:
            continue
        val, is_est = values[ch]
        details[ch] = SizeDetail(value=round(val, 1), range=[round(rng[0], 1), round(rng[1], 1)],
                                 distance=round(_distance(val + shift, rng[0], rng[1]), 1),
                                 estimated=is_est)

    reason = _size_reason(best, runner, details, estimated_any)
    return SizeRecommendResponse(
        size=best.size, confidence=confidence,  # type: ignore[arg-type]
        runner_up=runner[2].size if runner else None,
        reason=reason, details=details,
        inference_time_ms=round((time.perf_counter() - t0) * 1000, 3),
    )


def _size_reason(best, runner, details, estimated_any) -> str:
    inside = [ch for ch, d in details.items() if d.distance == 0.0]
    outside = [(ch, d.distance) for ch, d in details.items() if d.distance > 0.0]
    parts = []
    if inside:
        parts.append(f"your {', '.join(f'{ch} {details[ch].value:g} cm' for ch in inside)} "
                     f"{'sits' if len(inside) == 1 else 'sit'} in {best.size}'s range")
    if outside:
        parts.append(", ".join(f"{ch} {details[ch].value:g} cm is {d:g} cm outside {best.size}"
                               for ch, d in outside))
    reason = "; ".join(parts) if parts else f"{best.size} is the closest match"
    if runner is not None and runner[0] > 0:
        reason += f" (next best: {runner[2].size})"
    if estimated_any:
        reason += ". Based on your height and weight — add your measurements for a better fit."
    return reason


# ---------------------------------------------------------------- recommender (docs/09)
SIGNAL_WEIGHTS = {"reacted_liked": 3.0, "purchased": 2.5, "reviewed": 2.0,
                  "tried_on": 1.5, "viewed": 0.5, "reacted_did_not_like": -2.0}
RECENCY_HALF_LIFE_DAYS = 30.0
NEUTRAL_COLORS = {"black", "white", "grey", "gray", "beige", "navy"}
CATEGORY_COMPLEMENT = {"upper": "lower", "lower": "upper"}


def _event_weight(ev: HistoryEvent) -> float:
    if ev.type == "reacted":
        kind = {"liked": "reacted_liked", "did_not_like": "reacted_did_not_like"}.get(ev.reaction or "")
    elif ev.type == "reviewed":
        kind = "reviewed" if (ev.rating or 0) >= 4 else "viewed"
    else:
        kind = ev.type
    base = SIGNAL_WEIGHTS.get(kind or "", 0.0)
    decay = 0.5 ** (max(ev.age_days, 0.0) / RECENCY_HALF_LIFE_DAYS)
    return base * decay


def _price_bucket(price: float | None) -> str | None:
    if price is None:
        return None
    for i, edge in enumerate([100, 200, 400, 800, 1600]):
        if price < edge:
            return f"price_{i}"
    return "price_5"


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2]


def _item_features(item: CatalogItem) -> dict[str, float]:
    feats: dict[str, float] = {}
    if item.category:
        feats[f"cat:{item.category}"] = 1.0
    if item.color:
        feats[f"col:{item.color.lower()}"] = 1.0
    if item.brand:
        feats[f"brand:{item.brand}"] = 1.0
    if item.store_id:
        feats[f"store:{item.store_id}"] = 1.0
    pb = _price_bucket(item.price)
    if pb:
        feats[pb] = 1.0
    return feats


def _history_features(ev: HistoryEvent) -> dict[str, float]:
    feats: dict[str, float] = {}
    if ev.category:
        feats[f"cat:{ev.category}"] = 1.0
    if ev.color:
        feats[f"col:{ev.color.lower()}"] = 1.0
    if ev.brand:
        feats[f"brand:{ev.brand}"] = 1.0
    if ev.store_id:
        feats[f"store:{ev.store_id}"] = 1.0
    pb = _price_bucket(ev.price)
    if pb:
        feats[pb] = 1.0
    return feats


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _reason(user_vec: dict[str, float], item: CatalogItem, liked: bool) -> str:
    feats = _item_features(item)
    if liked and item.category and user_vec.get(f"cat:{item.category}"):
        return "Similar to a style you liked"
    for prefix, label in (("col:", "colour"), ("brand:", "brand"), ("store:", "store")):
        if any(k.startswith(prefix) and user_vec.get(k) for k in feats):
            return f"Matches the {label} you usually browse"
    return "Popular in this store"


class Recommender:
    """In-memory catalog snapshot + aggregate reaction stats."""

    def __init__(self) -> None:
        self.catalog: dict[str, CatalogItem] = {}
        self._reactions: Counter[str] = Counter()
        self._likes: Counter[str] = Counter()
        self._purchases: Counter[str] = Counter()

    def load_snapshot(self, items: list[CatalogItem]) -> int:
        self.catalog = {it.id: it for it in items}
        return len(self.catalog)

    def record_events(self, events) -> None:
        for ev in events:
            if ev.type == "reacted" and ev.reaction:
                self._reactions[ev.product_id] += 1
                if ev.reaction == "liked":
                    self._likes[ev.product_id] += 1
            elif ev.type == "purchased":
                self._purchases[ev.product_id] += 1

    def _liked_ratio(self, pid: str) -> float:
        total = self._reactions.get(pid, 0)
        return (self._likes.get(pid, 0) / total) if total else 0.0

    def _popularity(self, pid: str) -> float:
        return math.log1p(self._purchases.get(pid, 0))

    def _user_vector(self, history: list[HistoryEvent]):
        vec: dict[str, float] = {}
        liked = False
        seen: set[str] = set()
        for ev in history:
            seen.add(ev.product_id)
            if ev.type == "reacted" and ev.reaction == "liked":
                liked = True
            w = _event_weight(ev)
            if w == 0.0:
                continue
            for k, v in _history_features(ev).items():
                vec[k] = vec.get(k, 0.0) + w * v
        return vec, liked, seen, not vec

    def recommend(self, req: RecommendRequest) -> RecommendResponse:
        t0 = time.perf_counter()
        user_vec, liked, seen, cold_start = self._user_vector(req.history)

        candidate_ids = req.candidates if req.candidates is not None else list(self.catalog)
        fresh = [c for c in candidate_ids if c not in seen]
        candidate_ids = fresh or candidate_ids

        if cold_start:
            scored = self._cold_start(candidate_ids, req)
        else:
            scored = []
            for pid in candidate_ids:
                item = self.catalog.get(pid, CatalogItem(id=pid))
                base = _cosine(user_vec, _item_features(item))
                scored.append((base + 0.30 * self._liked_ratio(pid) + 0.15 * self._popularity(pid), pid, item))

        scored.sort(key=lambda s: s[0], reverse=True)
        top = scored[: req.context.limit]

        # diversity slot: replace the last item when the top is single-category
        if len(top) >= 5 and not cold_start:
            cats_in_top = {it.category for _, _, it in top if it.category}
            if len(cats_in_top) == 1:
                for s, pid, it in scored[req.context.limit:]:
                    if it.category and it.category not in cats_in_top:
                        top[-1] = (s, pid, it)
                        break

        items = [
            RecommendedItem(product_id=pid, score=round(float(s), 4),
                            reason=_reason(user_vec, it, liked),
                            outfit_with=self._outfit_with(it))
            for s, pid, it in top
        ]
        return RecommendResponse(items=items, strategy="content_based+reaction_rerank",
                                 cold_start=cold_start,
                                 inference_time_ms=round((time.perf_counter() - t0) * 1000, 3))

    def _cold_start(self, candidate_ids: list[str], req: RecommendRequest):
        out = []
        for pid in candidate_ids:
            item = self.catalog.get(pid, CatalogItem(id=pid))
            if req.context.category and item.category and item.category != req.context.category:
                continue
            if req.context.store_id and item.store_id and item.store_id != req.context.store_id:
                continue
            score = (item.rating or 0.0) / 5.0 * 0.6 + self._popularity(pid) * 0.3 + self._liked_ratio(pid) * 0.1
            out.append((score, pid, item))
        return out

    def _outfit_with(self, item: CatalogItem) -> list[str]:
        comp = CATEGORY_COMPLEMENT.get(item.category or "")
        if not comp:
            return []
        partners = [it for it in self.catalog.values() if it.category == comp and it.id != item.id]
        if item.color and item.color.lower() not in NEUTRAL_COLORS:
            partners = [p for p in partners if (p.color or "").lower() in NEUTRAL_COLORS]
        partners.sort(key=lambda p: (p.rating or 0.0), reverse=True)
        return [p.id for p in partners[:3]]
