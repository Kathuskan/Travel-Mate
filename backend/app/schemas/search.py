from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import FeeStatus, VerificationStatus
from app.repositories.destination_repo import FeeFilterType
from app.services.routing.base import TravelMode


class SearchRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    keyword: str | None = None
    radius_km: float = Field(default=10.0, gt=0.0, le=100.0)
    max_travel_minutes: float | None = Field(default=None, gt=0.0, le=600.0)
    travel_mode: TravelMode = TravelMode.DRIVING
    fee_type: FeeFilterType = FeeFilterType.BOTH
    categories: list[str] | None = None
    limit: int = Field(default=20, ge=1, le=50)
    offset: int = Field(default=0, ge=0)


class SearchResultItem(BaseModel):
    id: UUID
    name: str
    district: str
    categories: list[str]
    distance_km: float
    travel_minutes: float | None
    travel_mode: TravelMode
    fee_status: FeeStatus
    fee_amount_lkr: Decimal | None
    verification_status: VerificationStatus
    verified_at: datetime | None
    latitude: float
    longitude: float
    match_reasons: list[str]
    score: float


class SearchResponse(BaseModel):
    total: int
    limit: int
    offset: int
    completeness: Literal["complete", "partial", "unavailable"]
    routing_error: str | None = None
    results: list[SearchResultItem]
    suggestions: list[str] | None = None


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    parent_id: UUID | None = None


class PhotoResponse(BaseModel):
    id: UUID
    object_key: str | None = None
    source_url: str | None = None
    license: str
    attribution: str | None = None


class SourceResponse(BaseModel):
    id: UUID
    source_name: str
    source_url: str | None = None
    license: str
    observed_at: datetime | None = None


class DestinationDetailResponse(BaseModel):
    id: UUID
    name: str
    district: str
    description: str | None = None
    latitude: float
    longitude: float
    categories: list[CategoryResponse]
    fee_status: FeeStatus
    fee_amount_lkr: Decimal | None = None
    opening_hours: dict[str, Any] | None = None
    facilities: list[str] | None = None
    accessibility: dict[str, Any] | None = None
    seasonal_info: str | None = None
    contact_info: str | None = None
    verification_status: VerificationStatus
    data_quality_score: float
    imported_at: datetime
    verified_at: datetime | None = None
    photos: list[PhotoResponse]
    sources: list[SourceResponse]
