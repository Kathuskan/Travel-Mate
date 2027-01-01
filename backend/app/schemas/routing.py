from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.services.routing.base import TravelMode


class RouteEstimateRequest(BaseModel):
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lng: float = Field(..., ge=-180.0, le=180.0)
    destination_id: UUID
    travel_mode: TravelMode


class RouteEstimateResponse(BaseModel):
    duration_minutes: float
    route_distance_km: float
    provider: str
    estimated_at: datetime
    cached: bool
