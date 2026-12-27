from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.repositories.destination_repo import DestinationRepository, FeeFilterType
from app.schemas.search import (
    CategoryResponse,
    DestinationDetailResponse,
    PhotoResponse,
    SearchRequest,
    SearchResponse,
    SourceResponse,
)
from app.services.routing.base import TravelMode
from app.services.search.service import SearchService

router = APIRouter(prefix="/api/v1", tags=["search"])


def get_destination_repo() -> DestinationRepository:
    return DestinationRepository()


def get_search_service() -> SearchService:
    return SearchService()


@router.post("/search", response_model=SearchResponse)
def search_destinations(
    payload: SearchRequest,
    db: Annotated[Session, Depends(get_db)],
    search_service: Annotated[SearchService, Depends(get_search_service)],
) -> SearchResponse:
    return search_service.search(db, payload)


@router.get("/nearby", response_model=SearchResponse)
def nearby_destinations(
    latitude: Annotated[float, Query(ge=-90.0, le=90.0)],
    longitude: Annotated[float, Query(ge=-180.0, le=180.0)],
    db: Annotated[Session, Depends(get_db)],
    search_service: Annotated[SearchService, Depends(get_search_service)],
    radius_km: Annotated[float, Query(gt=0.0, le=100.0)] = 10.0,
    travel_mode: TravelMode = TravelMode.DRIVING,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SearchResponse:
    request = SearchRequest(
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        travel_mode=travel_mode,
        fee_type=FeeFilterType.BOTH,
        categories=None,
        keyword=None,
        limit=limit,
        offset=offset,
    )
    return search_service.search(db, request)


@router.get("/destinations/{destination_id}", response_model=DestinationDetailResponse)
def get_destination_detail(
    destination_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    repo: Annotated[DestinationRepository, Depends(get_destination_repo)],
) -> DestinationDetailResponse:
    result = repo.get_verified_by_id(db, destination_id)
    if result is None:
        raise AppError(
            status_code=404,
            error_code="DESTINATION_NOT_FOUND",
            message=f"Verified destination '{destination_id}' not found.",
        )

    dest, latitude, longitude = result
    return DestinationDetailResponse(
        id=dest.id,
        name=dest.name,
        district=dest.district,
        description=dest.description,
        latitude=latitude,
        longitude=longitude,
        categories=[
            CategoryResponse(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                parent_id=cat.parent_id,
            )
            for cat in dest.categories
        ],
        fee_status=dest.fee_status,
        fee_amount_lkr=dest.fee_amount_lkr,
        opening_hours=dest.opening_hours,
        facilities=dest.facilities,
        accessibility=dest.accessibility,
        seasonal_info=dest.seasonal_info,
        contact_info=dest.contact_info,
        verification_status=dest.verification_status,
        data_quality_score=float(dest.data_quality_score),
        imported_at=dest.imported_at,
        verified_at=dest.verified_at,
        photos=[
            PhotoResponse(
                id=photo.id,
                object_key=photo.object_key,
                source_url=photo.source_url,
                license=photo.license,
                attribution=photo.attribution,
            )
            for photo in dest.photos
        ],
        sources=[
            SourceResponse(
                id=src.id,
                source_name=src.source_name,
                source_url=src.source_url,
                license=src.license,
                observed_at=src.observed_at,
            )
            for src in dest.sources
        ],
    )


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    db: Annotated[Session, Depends(get_db)],
    repo: Annotated[DestinationRepository, Depends(get_destination_repo)],
) -> list[CategoryResponse]:
    categories = repo.list_categories(db)
    return [
        CategoryResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            parent_id=cat.parent_id,
        )
        for cat in categories
    ]
