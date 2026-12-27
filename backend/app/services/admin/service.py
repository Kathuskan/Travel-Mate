from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from sqlalchemy import cast, delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models.destination import Category, Destination, DestinationCategory
from app.models.enums import FeeStatus, ImportJobStatus, VerificationStatus
from app.models.operations import AuditLog, DataImportJob
from app.schemas.admin import (
    PILOT_REGIONS,
    AdminDestinationCreate,
    AdminDestinationResponse,
    AdminDestinationUpdate,
    AdminStatsResponse,
    AuditLogListResponse,
    AuditLogResponse,
    ImportJobResponse,
    ImportTriggerRequest,
    ReviewQueueResponse,
)
from app.workers.import_tasks import run_pilot_import

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_PILOT_JSON_PATH = REPO_ROOT / "data" / "reference" / "pilot_destinations.json"
STALE_VERIFICATION_DAYS = 30


def _point_wkt(lat: float, lng: float) -> WKTElement:
    return WKTElement(f"POINT({lng} {lat})", srid=4326)


def snapshot_destination(dest: Destination) -> dict[str, Any]:
    """Produce a JSON-serializable state snapshot for audit_logs."""
    return {
        "id": str(dest.id),
        "name": dest.name,
        "district": dest.district,
        "description": dest.description,
        "categories": [cat.slug for cat in (dest.categories or [])],
        "fee_status": (
            dest.fee_status.value
            if hasattr(dest.fee_status, "value")
            else str(dest.fee_status)
        ),
        "fee_amount_lkr": str(dest.fee_amount_lkr) if dest.fee_amount_lkr is not None else None,
        "opening_hours": dest.opening_hours,
        "facilities": dest.facilities,
        "accessibility": dest.accessibility,
        "seasonal_info": dest.seasonal_info,
        "contact_info": dest.contact_info,
        "verification_status": (
            dest.verification_status.value
            if hasattr(dest.verification_status, "value")
            else str(dest.verification_status)
        ),
        "data_quality_score": float(dest.data_quality_score),
        "imported_at": dest.imported_at.isoformat() if dest.imported_at else None,
        "verified_at": dest.verified_at.isoformat() if dest.verified_at else None,
    }


def _to_destination_response(
    dest: Destination,
    latitude: float | None = None,
    longitude: float | None = None,
) -> AdminDestinationResponse:
    return AdminDestinationResponse(
        id=dest.id,
        name=dest.name,
        district=dest.district,
        description=dest.description,
        latitude=latitude,
        longitude=longitude,
        categories=[cat.slug for cat in (dest.categories or [])],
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
    )


class AdminService:
    """Admin moderation, destination curation, audit logging, and import orchestration."""

    def list_review_queue(
        self,
        session: Session,
        *,
        status: VerificationStatus | None = None,
        district: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ReviewQueueResponse:
        location_geom = cast(Destination.location, Geometry(geometry_type="POINT", srid=4326))

        filters = []
        if status is not None:
            filters.append(Destination.verification_status == status)
        if district and district.strip():
            filters.append(Destination.district.ilike(district.strip()))

        count_stmt = select(func.count(Destination.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(session.scalar(count_stmt) or 0)

        stmt = (
            select(
                Destination,
                func.ST_Y(location_geom).label("latitude"),
                func.ST_X(location_geom).label("longitude"),
            )
            .options(selectinload(Destination.categories))
            .order_by(Destination.imported_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if filters:
            stmt = stmt.where(*filters)

        rows = session.execute(stmt).all()
        items = [
            _to_destination_response(row[0], float(row.latitude), float(row.longitude))
            for row in rows
        ]
        return ReviewQueueResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )

    def create_destination(
        self,
        session: Session,
        payload: AdminDestinationCreate,
        *,
        actor: str,
    ) -> AdminDestinationResponse:
        now = datetime.now(UTC)
        verified_at = now if payload.verification_status == VerificationStatus.VERIFIED else None

        entrance_loc = None
        if payload.entrance_latitude is not None and payload.entrance_longitude is not None:
            entrance_loc = _point_wkt(payload.entrance_latitude, payload.entrance_longitude)

        matched_categories: list[Category] = []
        if payload.categories:
            stmt = select(Category).where(Category.slug.in_(payload.categories))
            matched_categories = list(session.scalars(stmt).all())

        dest = Destination(
            id=uuid4(),
            name=payload.name.strip(),
            district=payload.district.strip(),
            description=payload.description,
            location=_point_wkt(payload.latitude, payload.longitude),
            entrance_location=entrance_loc,
            fee_status=payload.fee_status,
            fee_amount_lkr=payload.fee_amount_lkr,
            opening_hours=payload.opening_hours,
            facilities=payload.facilities,
            accessibility=payload.accessibility,
            seasonal_info=payload.seasonal_info,
            contact_info=payload.contact_info,
            verification_status=payload.verification_status,
            data_quality_score=payload.data_quality_score,
            imported_at=now,
            verified_at=verified_at,
        )
        dest.categories = matched_categories
        session.add(dest)
        session.flush()

        for cat in matched_categories:
            session.add(DestinationCategory(destination_id=dest.id, category_id=cat.id))

        audit = AuditLog(
            id=uuid4(),
            actor=actor,
            action="destination.create",
            entity_type="destination",
            entity_id=dest.id,
            before_state=None,
            after_state=snapshot_destination(dest),
            created_at=now,
        )
        session.add(audit)
        session.commit()

        return _to_destination_response(dest, payload.latitude, payload.longitude)

    def _get_destination_with_coords(
        self,
        session: Session,
        destination_id: UUID,
    ) -> tuple[Destination, float | None, float | None] | None:
        location_geom = cast(Destination.location, Geometry(geometry_type="POINT", srid=4326))
        stmt = (
            select(
                Destination,
                func.ST_Y(location_geom).label("latitude"),
                func.ST_X(location_geom).label("longitude"),
            )
            .options(selectinload(Destination.categories))
            .where(Destination.id == destination_id)
        )
        row = session.execute(stmt).first()
        if row is None:
            return None
        return row[0], float(row.latitude), float(row.longitude)

    def update_destination(
        self,
        session: Session,
        destination_id: UUID,
        patch: AdminDestinationUpdate,
        *,
        actor: str,
    ) -> AdminDestinationResponse:
        found = self._get_destination_with_coords(session, destination_id)
        if found is None:
            raise AppError(
                status_code=404,
                error_code="DESTINATION_NOT_FOUND",
                message=f"Destination '{destination_id}' not found.",
            )

        dest, current_lat, current_lng = found
        before_state = snapshot_destination(dest)
        previous_status = dest.verification_status
        fields_set = patch.model_fields_set

        simple_fields = (
            "name",
            "district",
            "description",
            "fee_status",
            "fee_amount_lkr",
            "opening_hours",
            "facilities",
            "accessibility",
            "seasonal_info",
            "contact_info",
            "data_quality_score",
        )
        for field_name in simple_fields:
            if field_name in fields_set:
                setattr(dest, field_name, getattr(patch, field_name))

        # Enforce Honest Unknowns after applying fee updates
        if dest.fee_status == FeeStatus.UNKNOWN and dest.fee_amount_lkr == 0:
            raise AppError(
                status_code=422,
                error_code="VALIDATION_ERROR",
                message="fee_amount_lkr must be null (never 0) when fee_status is 'unknown'.",
            )

        if "latitude" in fields_set or "longitude" in fields_set:
            new_lat = patch.latitude if patch.latitude is not None else current_lat
            new_lng = patch.longitude if patch.longitude is not None else current_lng
            if new_lat is not None and new_lng is not None:
                dest.location = _point_wkt(new_lat, new_lng)
                current_lat, current_lng = new_lat, new_lng

        if (
            "entrance_latitude" in fields_set
            and "entrance_longitude" in fields_set
            and patch.entrance_latitude is not None
            and patch.entrance_longitude is not None
        ):
            dest.entrance_location = _point_wkt(patch.entrance_latitude, patch.entrance_longitude)

        if "categories" in fields_set and patch.categories is not None:
            session.execute(
                delete(DestinationCategory).where(
                    DestinationCategory.destination_id == dest.id
                )
            )
            matched = list(
                session.scalars(select(Category).where(Category.slug.in_(patch.categories))).all()
            )
            dest.categories = matched
            for cat in matched:
                session.add(DestinationCategory(destination_id=dest.id, category_id=cat.id))

        now = datetime.now(UTC)
        action = "destination.update"
        if "verification_status" in fields_set and patch.verification_status is not None:
            dest.verification_status = patch.verification_status
            if patch.verification_status == VerificationStatus.VERIFIED:
                # Set verified_at on approval while preserving imported_at untouched
                dest.verified_at = now
                if previous_status != VerificationStatus.VERIFIED:
                    action = "destination.approve"
            elif patch.verification_status == VerificationStatus.REJECTED:
                action = "destination.reject"

        after_state = snapshot_destination(dest)
        audit = AuditLog(
            id=uuid4(),
            actor=actor,
            action=action,
            entity_type="destination",
            entity_id=dest.id,
            before_state=before_state,
            after_state=after_state,
            created_at=now,
        )
        session.add(audit)
        session.commit()

        return _to_destination_response(dest, current_lat, current_lng)

    def trigger_pilot_import(
        self,
        session: Session,
        payload: ImportTriggerRequest,
        *,
        actor: str,
    ) -> ImportJobResponse:
        if payload.region not in PILOT_REGIONS:
            raise AppError(
                status_code=400,
                error_code="INVALID_IMPORT_REGION",
                message=f"Unsupported pilot region '{payload.region}'.",
            )

        now = datetime.now(UTC)
        file_path = payload.file_path or str(DEFAULT_PILOT_JSON_PATH)
        job = DataImportJob(
            id=uuid4(),
            region=payload.region,
            status=ImportJobStatus.QUEUED,
            total_records=0,
            valid_records=0,
            duplicate_flags=0,
            error_summary=None,
            created_at=now,
            completed_at=None,
        )
        session.add(job)

        audit = AuditLog(
            id=uuid4(),
            actor=actor,
            action="import.trigger",
            entity_type="data_import_job",
            entity_id=job.id,
            before_state=None,
            after_state={
                "id": str(job.id),
                "region": job.region,
                "status": job.status.value,
                "file_path": file_path,
            },
            created_at=now,
        )
        session.add(audit)
        session.commit()

        run_pilot_import.delay(str(job.id), job.region, file_path)

        return ImportJobResponse(
            id=job.id,
            region=job.region,
            status=job.status,
            total_records=job.total_records,
            valid_records=job.valid_records,
            duplicate_flags=job.duplicate_flags,
            error_summary=job.error_summary,
            created_at=job.created_at,
            completed_at=job.completed_at,
        )

    def get_import_job(self, session: Session, job_id: UUID) -> ImportJobResponse:
        job = session.get(DataImportJob, job_id)
        if job is None:
            raise AppError(
                status_code=404,
                error_code="IMPORT_JOB_NOT_FOUND",
                message=f"Import job '{job_id}' not found.",
            )
        return ImportJobResponse(
            id=job.id,
            region=job.region,
            status=job.status,
            total_records=job.total_records,
            valid_records=job.valid_records,
            duplicate_flags=job.duplicate_flags,
            error_summary=job.error_summary,
            created_at=job.created_at,
            completed_at=job.completed_at,
        )

    def get_stats(
        self,
        session: Session,
        *,
        now: datetime | None = None,
    ) -> AdminStatsResponse:
        cutoff = (now or datetime.now(UTC)) - timedelta(days=STALE_VERIFICATION_DAYS)

        total = int(session.scalar(select(func.count(Destination.id))) or 0)
        verified = int(
            session.scalar(
                select(func.count(Destination.id)).where(
                    Destination.verification_status == VerificationStatus.VERIFIED
                )
            )
            or 0
        )
        pending = int(
            session.scalar(
                select(func.count(Destination.id)).where(
                    Destination.verification_status == VerificationStatus.PENDING
                )
            )
            or 0
        )
        rejected = int(
            session.scalar(
                select(func.count(Destination.id)).where(
                    Destination.verification_status == VerificationStatus.REJECTED
                )
            )
            or 0
        )
        needs_updating = int(
            session.scalar(
                select(func.count(Destination.id)).where(
                    Destination.verification_status == VerificationStatus.VERIFIED,
                    Destination.verified_at.is_not(None),
                    Destination.verified_at < cutoff,
                )
            )
            or 0
        )

        return AdminStatsResponse(
            total=total,
            verified=verified,
            pending=pending,
            rejected=rejected,
            needs_updating=needs_updating,
        )

    def list_audit_logs(
        self,
        session: Session,
        *,
        entity_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AuditLogListResponse:
        count_stmt = select(func.count(AuditLog.id))
        stmt = (
            select(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if entity_id is not None:
            count_stmt = count_stmt.where(AuditLog.entity_id == entity_id)
            stmt = stmt.where(AuditLog.entity_id == entity_id)

        total = int(session.scalar(count_stmt) or 0)
        rows = list(session.scalars(stmt).all())
        items = [
            AuditLogResponse(
                id=row.id,
                actor=row.actor,
                action=row.action,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                before_state=row.before_state,
                after_state=row.after_state,
                created_at=row.created_at,
            )
            for row in rows
        ]
        return AuditLogListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )
