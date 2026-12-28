from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.models.destination import Category, Destination, DestinationCategory, Source
from app.models.enums import FeeStatus, VerificationStatus
from geoalchemy2.elements import WKTElement
from sqlalchemy import select
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class PublishSummary:
    inserted_destinations: int
    linked_categories: int
    inserted_sources: int


def compute_data_quality_score(record: dict[str, Any]) -> float:
    """Compute a normalized 0.0-1.0 metadata completeness score."""
    checks = [
        bool(record.get("description")),
        bool(record.get("categories")),
        record.get("fee_status") in ("free", "paid"),
        record.get("opening_hours") is not None,
        bool(record.get("facilities")),
        record.get("accessibility") is not None,
        bool(record.get("seasonal_info")),
        bool(record.get("contact_info")),
    ]
    return round(sum(1 for passed in checks if passed) / len(checks), 2)


def _point_wkt(lat: float, lng: float) -> WKTElement:
    return WKTElement(f"POINT({lng} {lat})", srid=4326)


def publish_records(
    session: Session,
    records: list[dict[str, Any]],
    imported_at: datetime | None = None,
) -> PublishSummary:
    """Persist validated records into destinations, destination_categories, and sources.

    Enforces Verification Separation: always sets imported_at (UTC) and keeps
    verification_status='pending' and verified_at=None until human review.
    """
    timestamp = imported_at or datetime.now(UTC)
    categories_by_slug = {
        cat.slug: cat for cat in session.scalars(select(Category)).all()
    }

    inserted_destinations = 0
    linked_categories = 0
    inserted_sources = 0

    for record in records:
        entrance_location = None
        if record.get("entrance_lat") is not None and record.get("entrance_lng") is not None:
            entrance_location = _point_wkt(
                float(record["entrance_lat"]),
                float(record["entrance_lng"]),
            )

        destination = Destination(
            name=record["name"],
            district=record["district"],
            description=record.get("description"),
            location=_point_wkt(float(record["lat"]), float(record["lng"])),
            entrance_location=entrance_location,
            fee_status=FeeStatus(record["fee_status"]),
            fee_amount_lkr=record.get("fee_amount_lkr"),
            opening_hours=record.get("opening_hours"),
            facilities=record.get("facilities"),
            accessibility=record.get("accessibility"),
            seasonal_info=record.get("seasonal_info"),
            contact_info=record.get("contact_info"),
            verification_status=VerificationStatus.PENDING,
            data_quality_score=compute_data_quality_score(record),
            imported_at=timestamp,
            verified_at=None,
        )
        session.add(destination)
        session.flush()
        inserted_destinations += 1

        for slug in record.get("categories", []):
            category = categories_by_slug.get(slug)
            if category is not None:
                session.add(
                    DestinationCategory(
                        destination_id=destination.id,
                        category_id=category.id,
                    )
                )
                linked_categories += 1

        source = Source(
            destination_id=destination.id,
            source_name=record["source_name"],
            source_url=record.get("source_url"),
            license=record["license"],
            observed_at=timestamp,
            raw_payload=record.get("raw_payload"),
        )
        session.add(source)
        inserted_sources += 1

    session.commit()
    return PublishSummary(
        inserted_destinations=inserted_destinations,
        linked_categories=linked_categories,
        inserted_sources=inserted_sources,
    )
