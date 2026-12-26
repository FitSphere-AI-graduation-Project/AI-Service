"""Recommender tests (docs/09 §8)."""
from app.api.schemas import CatalogItem, HistoryEvent, RecommendContext, RecommendRequest
from app.services.engines import Recommender


def _catalog() -> list[CatalogItem]:
    return [
        CatalogItem(id="p1", title="Blue Oxford Shirt", category="upper", color="blue", brand="b1", store_id="s1", price=250, rating=4.2),
        CatalogItem(id="p2", title="Blue Linen Shirt", category="upper", color="blue", brand="b1", store_id="s1", price=270, rating=4.0),
        CatalogItem(id="p3", title="Red Polo", category="upper", color="red", brand="b2", store_id="s2", price=150, rating=3.5),
        CatalogItem(id="p4", title="Black Jeans", category="lower", color="black", brand="b1", store_id="s1", price=400, rating=4.5),
        CatalogItem(id="p5", title="White Trousers", category="lower", color="white", brand="b3", store_id="s3", price=500, rating=4.1),
    ]


def _rec() -> Recommender:
    r = Recommender()
    r.load_snapshot(_catalog())
    return r


def test_history_ranks_similar_items_first():
    rec = _rec()
    history = [
        HistoryEvent(product_id="p1", category="upper", color="blue", brand="b1", store_id="s1",
                     price=250, type="reacted", reaction="liked", age_days=1),
        HistoryEvent(product_id="p2", category="upper", color="blue", brand="b1", store_id="s1",
                     price=270, type="viewed", age_days=2),
    ]
    r = rec.recommend(RecommendRequest(user_id="u1", history=history, candidates=["p2", "p3", "p4"]))
    ids = [it.product_id for it in r.items]
    assert r.cold_start is False
    assert ids[0] in ("p2", "p4")  # p2 matches blue-shirt taste, p4 is outfit pair
    assert r.items[0].reason


def test_cold_start_uses_popularity():
    rec = _rec()
    r = rec.recommend(RecommendRequest(user_id="u2", history=[], context=RecommendContext(category="upper")))
    assert r.cold_start is True
    assert all(rec.catalog[i.product_id].category == "upper" for i in r.items)


def test_did_not_like_pushes_item_down():
    rec = _rec()
    liked = rec.recommend(RecommendRequest(
        user_id="u3",
        history=[HistoryEvent(product_id="p1", category="upper", color="red", brand="b2", store_id="s2",
                              price=150, type="reacted", reaction="liked", age_days=0)],
        candidates=["p2", "p3"]))
    disliked = rec.recommend(RecommendRequest(
        user_id="u3",
        history=[HistoryEvent(product_id="p1", category="upper", color="red", brand="b2", store_id="s2",
                              price=150, type="reacted", reaction="did_not_like", age_days=0)],
        candidates=["p2", "p3"]))
    assert [i.product_id for i in liked.items][0] == "p3"
    assert [i.product_id for i in disliked.items][0] != "p3"


def test_outfit_with_suggests_complementary_neutral():
    rec = _rec()
    r = rec.recommend(RecommendRequest(
        user_id="u4",
        history=[HistoryEvent(product_id="p1", category="upper", color="blue", brand="b1", store_id="s1",
                              price=250, type="viewed", age_days=0)],
        candidates=["p1"]))
    outfit = r.items[0].outfit_with
    assert "p4" in outfit  # black jeans = neutral lower
