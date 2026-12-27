from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from geoalchemy2 import Geography
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    Text,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import FeeStatus, VerificationStatus


def utcnow() -> datetime:
    return datetime.now(UTC)


def _enum_values(enum_cls: type[FeeStatus] | type[VerificationStatus]) -> list[str]:
    return [member.value for member in enum_cls]


class Destination(Base):
    __tablename__ = "destinations"
    __table_args__ = (
        Index("idx_destinations_location", "location", postgresql_using="gist"),
        Index("ix_destinations_verification_status", "verification_status"),
        Index("ix_destinations_district", "district"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    district: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=False,
    )
    entrance_location: Mapped[Any | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=True,
    )

    fee_status: Mapped[FeeStatus] = mapped_column(
        SAEnum(FeeStatus, name="fee_status_enum", values_callable=_enum_values),
        nullable=False,
        default=FeeStatus.UNKNOWN,
        server_default=FeeStatus.UNKNOWN.value,
    )
    fee_amount_lkr: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)

    opening_hours: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    facilities: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    accessibility: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    seasonal_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_info: Mapped[str | None] = mapped_column(Text, nullable=True)

    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status_enum", values_callable=_enum_values),
        nullable=False,
        default=VerificationStatus.PENDING,
        server_default=VerificationStatus.PENDING.value,
    )
    data_quality_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        server_default="0.0",
    )
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    categories: Mapped[list["Category"]] = relationship(
        secondary="destination_categories",
        back_populates="destinations",
    )
    photos: Mapped[list["DestinationPhoto"]] = relationship(
        back_populates="destination",
        cascade="all, delete-orphan",
    )
    sources: Mapped[list["Source"]] = relationship(
        back_populates="destination",
        cascade="all, delete-orphan",
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    parent_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    )

    destinations: Mapped[list[Destination]] = relationship(
        secondary="destination_categories",
        back_populates="categories",
    )


class DestinationCategory(Base):
    __tablename__ = "destination_categories"

    destination_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("destinations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    )


class DestinationPhoto(Base):
    __tablename__ = "destination_photos"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    destination_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("destinations.id", ondelete="CASCADE"),
        nullable=False,
    )
    object_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license: Mapped[str] = mapped_column(Text, nullable=False)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)

    destination: Mapped[Destination] = relationship(back_populates="photos")


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    destination_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("destinations.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    destination: Mapped[Destination] = relationship(back_populates="sources")
