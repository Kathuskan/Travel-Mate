from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.enums import FeeStatus, ImportJobStatus, VerificationStatus

PilotRegion = Literal["Kandy", "Nuwara Eliya", "Galle"]
PILOT_REGIONS: frozenset[str] = frozenset({"Kandy", "Nuwara Eliya", "Galle"})


class AdminDestinationCreate(BaseModel):
    name: str = Field(..., min_length=1)
    district: str = Field(..., min_length=1)
    description: str | None = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    entrance_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    entrance_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    categories: list[str] = Field(default_factory=list)
    fee_status: FeeStatus = FeeStatus.UNKNOWN
    fee_amount_lkr: Decimal | None = Field(default=None, ge=0)
    opening_hours: dict[str, Any] | None = None
    facilities: list[str] | None = None
    accessibility: dict[str, Any] | None = None
    seasonal_info: str | None = None
    contact_info: str | None = None
    verification_status: VerificationStatus = VerificationStatus.PENDING
    data_quality_score: float = Field(default=0.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_honest_unknowns(self) -> "AdminDestinationCreate":
        if self.fee_status == FeeStatus.UNKNOWN and self.fee_amount_lkr == 0:
            raise ValueError("fee_amount_lkr must be null (never 0) when fee_status is 'unknown'.")
        return self


class AdminDestinationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    district: str | None = Field(default=None, min_length=1)
    description: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    entrance_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    entrance_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    categories: list[str] | None = None
    fee_status: FeeStatus | None = None
    fee_amount_lkr: Decimal | None = Field(default=None, ge=0)
    opening_hours: dict[str, Any] | None = None
    facilities: list[str] | None = None
    accessibility: dict[str, Any] | None = None
    seasonal_info: str | None = None
    contact_info: str | None = None
    verification_status: VerificationStatus | None = None
    data_quality_score: float | None = Field(default=None, ge=0.0, le=1.0)


class AdminDestinationResponse(BaseModel):
    id: UUID
    name: str
    district: str
    description: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    categories: list[str]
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


class ReviewQueueResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminDestinationResponse]


class ImportTriggerRequest(BaseModel):
    region: PilotRegion
    file_path: str | None = None


class ImportJobResponse(BaseModel):
    id: UUID
    region: str
    status: ImportJobStatus
    total_records: int
    valid_records: int
    duplicate_flags: int
    error_summary: dict[str, Any] | None = None
    created_at: datetime
    completed_at: datetime | None = None


class AdminStatsResponse(BaseModel):
    total: int
    verified: int
    pending: int
    rejected: int
    needs_updating: int


class AuditLogResponse(BaseModel):
    id: UUID
    actor: str
    action: str
    entity_type: str
    entity_id: UUID | None = None
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AuditLogResponse]
