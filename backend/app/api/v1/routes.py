from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.models.destination import Destination
from app.schemas.routing import RouteEstimateRequest, RouteEstimateResponse
from app.services.routing.base import Coordinate, DestinationPoint, RoutingProviderError
from app.services.routing.service import RoutingService

router = APIRouter(prefix="/api/v1/routes", tags=["routing"])


def get_routing_service() -> RoutingService:
    return RoutingService()


def get_destination_point(session: Session, destination_id: UUID) -> DestinationPoint | None:
    """Resolve routing target coordinates, preferring entrance_location over location."""
    target_geom = cast(
        func.coalesce(Destination.entrance_location, Destination.location),
        Geometry(geometry_type="POINT", srid=4326),
    )
    stmt = select(
        Destination.id,
        func.ST_Y(target_geom).label("lat"),
        func.ST_X(target_geom).label("lng"),
    ).where(Destination.id == destination_id)

    row = session.execute(stmt).first()
    if row is None:
        return None
    return DestinationPoint(
        destination_id=row.id,
        lat=float(row.lat),
        lng=float(row.lng),
    )


@router.post("/estimate", response_model=RouteEstimateResponse)
def estimate_route(
    payload: RouteEstimateRequest,
    db: Annotated[Session, Depends(get_db)],
    routing_service: Annotated[RoutingService, Depends(get_routing_service)],
) -> RouteEstimateResponse:
    destination = get_destination_point(db, payload.destination_id)
    if destination is None:
        raise AppError(
            status_code=404,
            error_code="DESTINATION_NOT_FOUND",
            message=f"Destination '{payload.destination_id}' not found.",
        )

    origin = Coordinate(lat=payload.origin_lat, lng=payload.origin_lng)
    try:
        estimate = routing_service.estimate_for_destination(
            session=db,
            origin=origin,
            destination=destination,
            travel_mode=payload.travel_mode,
        )
    except RoutingProviderError as exc:
        raise AppError(
            status_code=503,
            error_code=exc.error_code,
            message=exc.message,
        ) from exc

    return RouteEstimateResponse(
        duration_minutes=round(estimate.duration_seconds / 60.0, 1),
        route_distance_km=round(estimate.distance_meters / 1000.0, 2),
        provider=estimate.provider,
        estimated_at=estimate.estimated_at,
        cached=estimate.cached,
    )
