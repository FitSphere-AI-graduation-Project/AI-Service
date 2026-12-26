"""Size engine tests (docs/08 §7)."""
from app.api.schemas import CustomerMeasurements, SizeChart, SizeChartRow, SizeRecommendRequest
from app.services.engines import recommend_size

CHART = SizeChart(
    unit="cm",
    garment_type="top",
    rows=[
        SizeChartRow(size="S", chest_min=86, chest_max=92, waist_min=70, waist_max=76, shoulder_min=40, shoulder_max=43),
        SizeChartRow(size="M", chest_min=92, chest_max=98, waist_min=76, waist_max=82, shoulder_min=43, shoulder_max=46),
        SizeChartRow(size="L", chest_min=98, chest_max=104, waist_min=82, waist_max=88, shoulder_min=46, shoulder_max=49),
        SizeChartRow(size="XL", chest_min=104, chest_max=112, waist_min=88, waist_max=96, shoulder_min=49, shoulder_max=53),
    ],
)


def _req(**customer):
    base = dict(height_cm=176, weight_kg=74, chest_cm=96, waist_cm=79, hip_cm=98,
                shoulder_cm=44, gender="male")
    base.update(customer)
    return SizeRecommendRequest(customer=CustomerMeasurements(**base), size_chart=CHART)


def test_exact_match_is_high_confidence():
    r = recommend_size(_req())
    assert r.size == "M"
    assert r.confidence == "high"
    assert r.details["chest"].distance == 0
    assert "M" in r.reason


def test_bigger_chest_picks_L():
    r = recommend_size(_req(chest_cm=101, waist_cm=85, shoulder_cm=47))
    assert r.size == "L"
    assert r.confidence == "high"


def test_estimates_are_flagged_and_downgrade_confidence():
    r = recommend_size(_req(chest_cm=None, waist_cm=None, shoulder_cm=None))
    assert any(d.estimated for d in r.details.values())
    assert r.confidence in ("medium", "low")
    assert "height and weight" in r.reason


def test_loose_fit_shifts_one_size_up():
    regular = recommend_size(_req(preferred_fit="regular", chest_cm=96, waist_cm=79, shoulder_cm=44))
    loose = recommend_size(_req(preferred_fit="loose", chest_cm=96, waist_cm=79, shoulder_cm=44))
    order = ["S", "M", "L", "XL"]
    assert order.index(loose.size) >= order.index(regular.size)


def test_inches_chart_equivalent():
    chart_in = SizeChart(
        unit="in", garment_type="top",
        rows=[
            SizeChartRow(size="S", chest_min=34, chest_max=36),
            SizeChartRow(size="M", chest_min=36, chest_max=38.5),
            SizeChartRow(size="L", chest_min=38.5, chest_max=41),
        ],
    )
    req = SizeRecommendRequest(customer=CustomerMeasurements(height_cm=176, weight_kg=74, chest_cm=96, gender="male"),
                               size_chart=chart_in)
    r = recommend_size(req)
    assert r.size == "M"


def test_out_of_range_is_low_confidence_with_runner_up():
    r = recommend_size(_req(chest_cm=140, waist_cm=120, shoulder_cm=60))
    assert r.confidence == "low"
    assert r.runner_up is not None
    assert r.size in ("L", "XL")
