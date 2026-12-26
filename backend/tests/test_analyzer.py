"""Analytics / group-offer suggestion tests (docs/03)."""
from datetime import date

from app.api.schemas import AnalyticsEvent, AnalyzeRequest
from app.services.analyzer.insights import analyze


def _ev(pid, typ, user="u1", **kw):
    return AnalyticsEvent(user_id=user, product_id=pid, store_id="s1", type=typ, **kw)


def test_counts_and_rates():
    events = [
        _ev("p1", "viewed", "u1", ts="2026-12-01T10:00:00Z"),
        _ev("p1", "viewed", "u1", ts="2026-12-01T11:00:00Z"),  # duplicate same day -> counted once
        _ev("p1", "viewed", "u2", ts="2026-12-01T12:00:00Z"),
        _ev("p1", "tried_on", "u1", ts="2026-12-01T12:05:00Z"),
        _ev("p1", "tried_on", "u2", ts="2026-12-01T12:06:00Z"),
        _ev("p1", "purchased", "u1", ts="2026-12-02T09:00:00Z"),
        _ev("p1", "reviewed", "u1", rating=5, ts="2026-12-03T09:00:00Z"),
        _ev("p1", "reacted", "u1", reaction="liked", ts="2026-12-03T09:00:00Z"),
        _ev("p2", "reacted", "u2", reaction="did_not_like", ts="2026-12-03T09:00:00Z"),
    ]
    res = analyze(AnalyzeRequest(store_id="s1", events=events))
    m = res.metrics
    assert m.views == 2          # dedup per user/day
    assert m.try_ons == 2
    assert m.purchases == 1
    assert m.try_on_to_purchase_rate == 0.5
    assert m.view_to_try_on_rate == 1.0
    assert m.avg_rating == 5.0
    assert res.reaction_split["liked"] == 0.5


def test_date_range_filters():
    events = [_ev("p1", "viewed", "u1", ts="2026-12-01T10:00:00Z"),
              _ev("p1", "viewed", "u2", ts="2026-12-20T10:00:00Z")]
    res = analyze(AnalyzeRequest(store_id="s1", events=events,
                                 date_from=date(2026, 12, 15), date_to=date(2026, 12, 31)))
    assert res.metrics.views == 1


def test_group_offer_suggestion_for_strong_product():
    events = []
    for i in range(30):
        events.append(_ev("p1", "tried_on", f"u{i}", category="upper", ts=f"2026-12-{(i % 20) + 1:02d}T10:00:00Z"))
    for i in range(12):
        events.append(_ev("p1", "purchased", f"u{i}", category="upper", ts="2026-12-05T10:00:00Z"))
    res = analyze(AnalyzeRequest(store_id="s1", events=events, cost_price=80, list_price=300))
    assert res.top_products[0].product_id == "p1"
    assert res.group_offer_suggestions, "expected at least one suggestion"
    s = res.group_offer_suggestions[0]
    assert s.product_id == "p1"
    assert 10 <= s.suggested_discount_pct <= 35
    assert s.expected_margin_ok in (True, False)
    assert s.basis
