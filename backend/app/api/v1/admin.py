from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import require_admin_api_key
from app.core.db import get_db
from app.models.enums import VerificationStatus
from app.schemas.admin import (
    AdminDestinationCreate,
    AdminDestinationResponse,
    AdminDestinationUpdate,
    AdminStatsResponse,
    AuditLogListResponse,
    ImportJobResponse,
    ImportTriggerRequest,
    ReviewQueueResponse,
)
from app.services.admin.service import AdminService

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin_api_key)],
)


def get_admin_service() -> AdminService:
    return AdminService()


@router.get("/review-queue", response_model=ReviewQueueResponse)
def get_review_queue(
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    status: VerificationStatus | None = None,
    district: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReviewQueueResponse:
    return admin_service.list_review_queue(
        db,
        status=status,
        district=district,
        limit=limit,
        offset=offset,
    )


@router.post("/destinations", response_model=AdminDestinationResponse, status_code=201)
def create_destination(
    payload: AdminDestinationCreate,
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    actor: Annotated[str, Depends(require_admin_api_key)],
) -> AdminDestinationResponse:
    return admin_service.create_destination(db, payload, actor=actor)


@router.patch("/destinations/{destination_id}", response_model=AdminDestinationResponse)
def update_destination(
    destination_id: UUID,
    payload: AdminDestinationUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    actor: Annotated[str, Depends(require_admin_api_key)],
) -> AdminDestinationResponse:
    return admin_service.update_destination(db, destination_id, payload, actor=actor)


@router.post("/imports", response_model=ImportJobResponse, status_code=202)
def trigger_import(
    payload: ImportTriggerRequest,
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    actor: Annotated[str, Depends(require_admin_api_key)],
) -> ImportJobResponse:
    return admin_service.trigger_pilot_import(db, payload, actor=actor)


@router.get("/imports/{job_id}", response_model=ImportJobResponse)
def get_import_job(
    job_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
) -> ImportJobResponse:
    return admin_service.get_import_job(db, job_id)


@router.get("/stats", response_model=AdminStatsResponse)
def get_admin_stats(
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
) -> AdminStatsResponse:
    return admin_service.get_stats(db)


@router.get("/audit-logs", response_model=AuditLogListResponse)
def get_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    entity_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditLogListResponse:
    return admin_service.list_audit_logs(
        db,
        entity_id=entity_id,
        limit=limit,
        offset=offset,
    )
