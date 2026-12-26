"""Store analytics + group-buy suggestions (docs/03 §3).

Pure-Python aggregation of AnalyticsEvent lists. Used by POST /api/v1/analyze.
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    GroupOfferSuggestion,
    StoreMetrics,
    TopProduct,
)


def _in_range(ts: str | None, d_from: date | None, d_to: date | None) -> bool:
    if not ts or (d_from is None and d_to is None):
        return True
    day = ts[:10]
    if d_from and day < d_from.isoformat():
        return False
    if d_to and day > d_to.isoformat():
        return False
    return True


def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    events = [e for e in req.events if (req.store_id is None or e.store_id in (None, req.store_id))
              and _in_range(e.ts, req.date_from, req.date_to)]

    # ---- per-product counters -------------------------------------------------
    views: Counter[str] = Counter()
    tryons: Counter[str] = Counter()
    purchases: Counter[str] = Counter()
    ratings: defaultdict[str, list[float]] = defaultdict(list)
    product_category: dict[str, str | None] = {}
    reactions: Counter[str] = Counter()
    daily_tryons: defaultdict[str, Counter[str]] = defaultdict(Counter)

    # deduplicate views per (user, product, day)
    seen_views: set[tuple[str, str, str]] = set()

    for e in events:
        product_category.setdefault(e.product_id, e.category)
        day = (e.ts or "")[:10]
        if e.type == "viewed":
            key = (e.user_id, e.product_id, day)
            if key not in seen_views:
                seen_views.add(key)
                views[e.product_id] += 1
        elif e.type == "tried_on":
            tryons[e.product_id] += 1
            if day:
                daily_tryons[e.product_id][day] += 1
        elif e.type == "purchased":
            purchases[e.product_id] += 1
        elif e.type == "reviewed" and e.rating is not None:
            ratings[e.product_id].append(e.rating)
        elif e.type == "reacted" and e.reaction:
            reactions[e.reaction] += 1

    total_views = sum(views.values())
    total_tryons = sum(tryons.values())
    total_purchases = sum(purchases.values())
    all_ratings = [r for rs in ratings.values() for r in rs]

    metrics = StoreMetrics(
        views=total_views,
        try_ons=total_tryons,
        purchases=total_purchases,
        try_on_to_purchase_rate=round(total_purchases / total_tryons, 4) if total_tryons else 0.0,
        view_to_try_on_rate=round(total_tryons / total_views, 4) if total_views else 0.0,
        avg_rating=round(statistics.fmean(all_ratings), 2) if all_ratings else None,
    )

    all_pids = set(views) | set(tryons) | set(purchases)
    ranked = sorted(all_pids, key=lambda p: (purchases[p], tryons[p]), reverse=True)
    top_products = [TopProduct(product_id=p, purchases=purchases[p], try_ons=tryons[p]) for p in ranked[:5]]
    under = [TopProduct(product_id=p, purchases=purchases[p], try_ons=tryons[p])
             for p in all_pids if views[p] >= 50 and tryons[p] <= max(1, views[p] * 0.02)]
    under.sort(key=lambda t: t.purchases)
    under_performers = under[:5]

    total_reactions = sum(reactions.values()) or 1
    reaction_split = {k: round(reactions.get(k, 0) / total_reactions, 3)
                      for k in ("liked", "normal", "did_not_like")}

    suggestions = _group_offer_suggestions(
        all_pids, tryons, purchases, views, daily_tryons, product_category,
        req.cost_price, req.list_price,
    )

    return AnalyzeResponse(
        store_id=req.store_id,
        window={"from": req.date_from.isoformat() if req.date_from else None,
                "to": req.date_to.isoformat() if req.date_to else None},
        metrics=metrics,
        top_products=top_products,
        under_performers=under_performers,
        reaction_split=reaction_split,
        group_offer_suggestions=suggestions,
    )


def _group_offer_suggestions(pids, tryons, purchases, views, daily_tryons,
                             product_category, cost_price, list_price) -> list[GroupOfferSuggestion]:
    """FR-17: pick products that show stable, high conversion demand."""
    candidates = [p for p in pids if purchases[p] + tryons[p] >= 10]
    if not candidates:
        return []

    demand = {p: tryons[p] + 2 * purchases[p] for p in candidates}
    conv = {p: (purchases[p] / tryons[p]) if tryons[p] else 0.0 for p in candidates}

    def vol(p: str) -> float:
        daily = daily_tryons.get(p)
        if not daily or len(daily) < 2:
            return 0.0
        vals = list(daily.values())
        mean = statistics.fmean(vals)
        return (statistics.pstdev(vals) / mean) if mean else 0.0

    max_demand = max(demand.values()) or 1.0
    max_vol = max(max(vol(p) for p in candidates), 1.0)

    suggestions: list[GroupOfferSuggestion] = []
    for p in sorted(candidates, key=lambda p: demand[p], reverse=True):
        # absolute score in [0, 1]: strong demand, good conversion, stable demand
        score = 0.45 * (demand[p] / max_demand) + 0.35 * min(conv[p], 1.0) + 0.20 * (1 - min(vol(p) / max_vol, 1.0))
        if score < 0.5:
            continue
        discount = max(10, min(35, round(conv[p] * 100)))
        margin_ok: bool | None = None
        if cost_price is not None and list_price:
            margin_ok = list_price * (1 - discount / 100.0) > cost_price
        basis = (f"strong demand (try-ons+purchases), conversion {conv[p]:.0%}, "
                 f"volatility {vol(p):.2f}")
        suggestions.append(GroupOfferSuggestion(
            product_id=p,
            category=product_category.get(p),
            suggested_min_buyers=max(5, min(50, round(demand[p] / 10))),
            suggested_discount_pct=discount,
            expected_margin_ok=margin_ok,
            confidence=round(min(1.0, 0.4 + 0.3 * min(conv[p], 1.0) + 0.2 * (1 - min(vol(p), 1.0))), 2),
            basis=basis,
        ))
    suggestions.sort(key=lambda s: s.confidence, reverse=True)
    return suggestions[:5]
