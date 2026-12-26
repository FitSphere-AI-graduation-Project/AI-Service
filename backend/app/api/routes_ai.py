"""FastAPI routes: size, recommendations, catalog, events, analytics."""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request

from app.api.routes_tryon import require_internal_key
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CatalogSnapshotRequest,
    CatalogSnapshotResponse,
    EventsRequest,
    EventsResponse,
    RecommendRequest,
    RecommendResponse,
    SizeRecommendRequest,
    SizeRecommendResponse,
)
from app.core.errors import ServiceError
from app.services.analyzer.insights import analyze as run_analyze
from app.services.engines import Recommender, recommend_size

router = APIRouter(prefix="/api/v1", tags=["ai"], dependencies=[Depends(require_internal_key)])


def get_recommender(request: Request) -> Recommender:
    return request.app.state.recommender


@router.post("/size/recommend", response_model=SizeRecommendResponse)
async def size_recommend(req: SizeRecommendRequest) -> SizeRecommendResponse:
    try:
        return recommend_size(req)
    except ValueError as exc:
        code = str(exc) or "chart_empty"
        raise ServiceError(code, f"size chart problem: {code}", status=422) from exc


@router.post("/recommend", response_model=RecommendResponse)
async def recommend(req: RecommendRequest, rec: Recommender = Depends(get_recommender)) -> RecommendResponse:
    return rec.recommend(req)


@router.put("/catalog/snapshot", response_model=CatalogSnapshotResponse)
async def catalog_snapshot(req: CatalogSnapshotRequest, rec: Recommender = Depends(get_recommender)) -> CatalogSnapshotResponse:
    accepted = rec.load_snapshot(req.items)
    return CatalogSnapshotResponse(accepted=accepted, replaced=True,
                                   updated_at=datetime.now(UTC).isoformat(timespec="seconds"))


@router.post("/events", response_model=EventsResponse)
async def events(req: EventsRequest, rec: Recommender = Depends(get_recommender)) -> EventsResponse:
    rec.record_events(req.events)
    return EventsResponse(accepted=len(req.events))


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    return run_analyze(req)
