"""Pydantic request/response models — the authoritative shapes.

These mirror docs/12_API_Reference.md. Any change here must update the doc
(CI diffs docs/openapi_v1.json).
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Category = Literal["upper", "lower", "full"]
Confidence = Literal["high", "medium", "low"]
Reaction = Literal["liked", "normal", "did_not_like"]
JobStatus = Literal["queued", "running", "done", "failed"]


# ---------------------------------------------------------------- health
class HealthResponse(BaseModel):
    status: Literal["ok", "warming_up"]
    version: str
    device: str
    gpu: str | None = None
    vram_total_gb: float | None = None
    models_loaded: list[str] = Field(default_factory=list)
    queue_depth: int = 0
    uptime_s: int = 0


# ---------------------------------------------------------------- try-on
class TryOnOptions(BaseModel):
    steps: int = Field(default=30, ge=10, le=50)
    seed: int | None = None
    return_b64: bool = True


class TryOnRequest(BaseModel):
    person_image_b64: str
    garment_image_b64: str
    category: Category
    options: TryOnOptions = Field(default_factory=TryOnOptions)
    retain: bool = False

    @field_validator("person_image_b64", "garment_image_b64")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or len(v) < 32:
            raise ValueError("image payload is empty or too short")
        return v


class TryOnAccepted(BaseModel):
    job_id: str
    status: JobStatus
    eta_ms: int
    queue_depth: int = 0


class JobError(BaseModel):
    code: str
    message: str
    retry_after: int | None = None


class PrivacyInfo(BaseModel):
    retained: bool = False
    stored_files: int = 0


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: float = 0.0
    stage: str | None = None
    result_image_b64: str | None = None
    inference_time_ms: int | None = None
    model_used: str | None = None
    device: str | None = None
    privacy: PrivacyInfo | None = None
    error: JobError | None = None


# ---------------------------------------------------------------- size
class CustomerMeasurements(BaseModel):
    height_cm: float = Field(gt=100, lt=260)
    weight_kg: float = Field(gt=25, lt=300)
    chest_cm: float | None = Field(default=None, gt=40, lt=200)
    waist_cm: float | None = Field(default=None, gt=40, lt=200)
    hip_cm: float | None = Field(default=None, gt=40, lt=200)
    shoulder_cm: float | None = Field(default=None, gt=20, lt=80)
    inseam_cm: float | None = Field(default=None, gt=40, lt=120)
    preferred_fit: Literal["slim", "regular", "loose"] = "regular"
    gender: Literal["male", "female", "unspecified"] = "unspecified"


class SizeChartRow(BaseModel):
    size: str
    chest_min: float | None = None
    chest_max: float | None = None
    waist_min: float | None = None
    waist_max: float | None = None
    hip_min: float | None = None
    hip_max: float | None = None
    shoulder_min: float | None = None
    shoulder_max: float | None = None
    inseam_min: float | None = None
    inseam_max: float | None = None


class SizeChart(BaseModel):
    unit: Literal["cm", "in"]
    rows: list[SizeChartRow]
    garment_type: Literal["top", "bottom", "dress"]
    fit: Literal["slim", "regular", "loose"] = "regular"


class SizeRecommendRequest(BaseModel):
    customer: CustomerMeasurements
    size_chart: SizeChart


class SizeDetail(BaseModel):
    value: float
    range: list[float]
    distance: float
    estimated: bool = False


class SizeRecommendResponse(BaseModel):
    size: str
    confidence: Confidence
    runner_up: str | None = None
    reason: str
    details: dict[str, SizeDetail]
    inference_time_ms: float


# ---------------------------------------------------------------- recommend
class HistoryEvent(BaseModel):
    product_id: str
    category: str | None = None
    color: str | None = None
    brand: str | None = None
    store_id: str | None = None
    price: float | None = None
    type: Literal["viewed", "tried_on", "purchased", "reviewed", "reacted"]
    reaction: Reaction | None = None
    rating: float | None = None
    age_days: float = 0.0


class RecommendContext(BaseModel):
    category: str | None = None
    store_id: str | None = None
    limit: int = Field(default=10, ge=1, le=50)


class RecommendRequest(BaseModel):
    user_id: str
    context: RecommendContext = Field(default_factory=RecommendContext)
    history: list[HistoryEvent] = Field(default_factory=list)
    candidates: list[str] | None = None


class RecommendedItem(BaseModel):
    product_id: str
    score: float
    reason: str
    outfit_with: list[str] = Field(default_factory=list)


class RecommendResponse(BaseModel):
    items: list[RecommendedItem]
    strategy: str
    cold_start: bool
    inference_time_ms: float


# ---------------------------------------------------------------- catalog
class CatalogItem(BaseModel):
    id: str
    title: str = ""
    description: str = ""
    category: str | None = None
    color: str | None = None
    brand: str | None = None
    store_id: str | None = None
    price: float | None = None
    rating: float | None = None


class CatalogSnapshotRequest(BaseModel):
    items: list[CatalogItem]


class CatalogSnapshotResponse(BaseModel):
    accepted: int
    replaced: bool
    updated_at: str


# ---------------------------------------------------------------- events / analyze
class AnalyticsEvent(BaseModel):
    user_id: str
    product_id: str
    store_id: str | None = None
    type: Literal["viewed", "tried_on", "purchased", "reviewed", "reacted"]
    category: str | None = None
    color: str | None = None
    size: str | None = None
    ts: str | None = None
    reaction: Reaction | None = None
    rating: float | None = None


class EventsRequest(BaseModel):
    events: list[AnalyticsEvent]


class EventsResponse(BaseModel):
    accepted: int
    rejected: int = 0


class AnalyzeRequest(BaseModel):
    store_id: str
    date_from: date | None = None
    date_to: date | None = None
    events: list[AnalyticsEvent] = Field(default_factory=list)
    cost_price: float | None = None
    list_price: float | None = None


class GroupOfferSuggestion(BaseModel):
    product_id: str
    category: str | None = None
    suggested_min_buyers: int
    suggested_discount_pct: int
    expected_margin_ok: bool | None = None
    confidence: float
    basis: str


class StoreMetrics(BaseModel):
    views: int
    try_ons: int
    purchases: int
    try_on_to_purchase_rate: float
    view_to_try_on_rate: float
    avg_rating: float | None = None


class TopProduct(BaseModel):
    product_id: str
    purchases: int
    try_ons: int


class AnalyzeResponse(BaseModel):
    store_id: str
    window: dict[str, str | None]
    metrics: StoreMetrics
    top_products: list[TopProduct]
    under_performers: list[TopProduct]
    reaction_split: dict[str, float]
    group_offer_suggestions: list[GroupOfferSuggestion]


# ---------------------------------------------------------------- error
class ErrorDetail(BaseModel):
    code: str
    message: str
    retry_after: int | None = None


class ErrorResponse(BaseModel):
    detail: ErrorDetail
