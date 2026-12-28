from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from geoalchemy2 import Geography, Geometry
from sqlalchemy import Select, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.destination import Category, Destination
from app.models.enums import FeeStatus, VerificationStatus


class FeeFilterType(StrEnum):
    FREE = "free"
    PAID = "paid"
    BOTH = "both"


@dataclass(frozen=True)
class DestinationCandidate:
    id: UUID
    name: str
    district: str
    description: str | None
    latitude: float
    longitude: float
    route_latitude: float
    route_longitude: float
    distance_km: float
    categories: list[str]
    category_names: list[str]
    fee_status: FeeStatus
    fee_amount_lkr: Decimal | None
    verification_status: VerificationStatus
    verified_at: datetime | None
    data_quality_score: float


class DestinationRepository:
    """PostGIS spatial and structured read repository for public destination queries."""

    def build_candidate_query(
        self,
        *,
        latitude: float,
        longitude: float,
        radius_km: float,
        fee_type: FeeFilterType = FeeFilterType.BOTH,
        categories: list[str] | None = None,
        keyword: str | None = None,
    ) -> Select:
        origin_geog = cast(
            func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326),
            Geography(geometry_type="POINT", srid=4326),
        )
        location_geom = cast(Destination.location, Geometry(geometry_type="POINT", srid=4326))
        route_geom = cast(
            func.coalesce(Destination.entrance_location, Destination.location),
            Geometry(geometry_type="POINT", srid=4326),
        )

        stmt = (
            select(
                Destination,
                func.ST_Distance(Destination.location, origin_geog).label("distance_meters"),
                func.ST_Y(location_geom).label("latitude"),
                func.ST_X(location_geom).label("longitude"),
                func.ST_Y(route_geom).label("route_latitude"),
                func.ST_X(route_geom).label("route_longitude"),
            )
            .options(selectinload(Destination.categories))
            .where(
                Destination.verification_status == VerificationStatus.VERIFIED,
                func.ST_DWithin(Destination.location, origin_geog, radius_km * 1000.0),
            )
        )

        # Strict fee compliance: 'unknown' NEVER matches 'free' or 'paid'
        if fee_type == FeeFilterType.FREE:
            stmt = stmt.where(Destination.fee_status == FeeStatus.FREE)
        elif fee_type == FeeFilterType.PAID:
            stmt = stmt.where(Destination.fee_status == FeeStatus.PAID)

        if categories:
            stmt = stmt.where(Destination.categories.any(Category.slug.in_(categories)))

        if keyword and keyword.strip():
            pattern = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    Destination.name.ilike(pattern),
                    Destination.description.ilike(pattern),
                )
            )

        return stmt

    def find_candidates(
        self,
        session: Session,
        *,
        latitude: float,
        longitude: float,
        radius_km: float,
        fee_type: FeeFilterType = FeeFilterType.BOTH,
        categories: list[str] | None = None,
        keyword: str | None = None,
    ) -> list[DestinationCandidate]:
        stmt = self.build_candidate_query(
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            fee_type=fee_type,
            categories=categories,
            keyword=keyword,
        )
        rows = session.execute(stmt).all()
        candidates: list[DestinationCandidate] = []
        for row in rows:
            dest: Destination = row[0]
            candidates.append(
                DestinationCandidate(
                    id=dest.id,
                    name=dest.name,
                    district=dest.district,
                    description=dest.description,
                    latitude=float(row.latitude),
                    longitude=float(row.longitude),
                    route_latitude=float(row.route_latitude),
                    route_longitude=float(row.route_longitude),
                    distance_km=round(float(row.distance_meters) / 1000.0, 2),
                    categories=[cat.slug for cat in dest.categories],
                    category_names=[cat.name for cat in dest.categories],
                    fee_status=dest.fee_status,
                    fee_amount_lkr=dest.fee_amount_lkr,
                    verification_status=dest.verification_status,
                    verified_at=dest.verified_at,
                    data_quality_score=float(dest.data_quality_score),
                )
            )
        return candidates

    def get_verified_by_id(
        self,
        session: Session,
        destination_id: UUID,
    ) -> tuple[Destination, float, float] | None:
        location_geom = cast(Destination.location, Geometry(geometry_type="POINT", srid=4326))
        stmt = (
            select(
                Destination,
                func.ST_Y(location_geom).label("latitude"),
                func.ST_X(location_geom).label("longitude"),
            )
            .options(
                selectinload(Destination.categories),
                selectinload(Destination.photos),
                selectinload(Destination.sources),
            )
            .where(
                Destination.id == destination_id,
                Destination.verification_status == VerificationStatus.VERIFIED,
            )
        )
        row = session.execute(stmt).first()
        if row is None:
            return None
        dest: Destination = row[0]
        if dest.verification_status != VerificationStatus.VERIFIED:
            return None
        return dest, float(row.latitude), float(row.longitude)

    def list_categories(self, session: Session) -> list[Category]:
        stmt = select(Category).order_by(Category.name.asc())
        return list(session.scalars(stmt).all())
