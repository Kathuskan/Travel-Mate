import importlib.util
from pathlib import Path
from uuid import UUID

from geoalchemy2 import Geography
from sqlalchemy import DateTime, Numeric
from sqlalchemy.dialects.postgresql import JSONB

from app.core.config import Settings
from app.core.db import Base
from app.core.seed_categories import INITIAL_CATEGORIES
from app.models import (
    AuditLog,
    Category,
    DataImportJob,
    Destination,
    DestinationCategory,
    DestinationPhoto,
    FeeStatus,
    ImportJobStatus,
    RouteCache,
    Source,
    VerificationStatus,
)

EXPECTED_TABLES = {
    "destinations",
    "categories",
    "destination_categories",
    "destination_photos",
    "sources",
    "route_cache",
    "audit_logs",
    "data_import_jobs",
}


def test_all_p0_tables_registered() -> None:
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))


def test_destinations_spatial_and_gist_index() -> None:
    table = Destination.__table__

    location_col = table.c.location
    assert location_col.nullable is False
    assert isinstance(location_col.type, Geography)
    assert location_col.type.geometry_type == "POINT"
    assert location_col.type.srid == 4326

    entrance_col = table.c.entrance_location
    assert entrance_col.nullable is True
    assert isinstance(entrance_col.type, Geography)
    assert entrance_col.type.geometry_type == "POINT"
    assert entrance_col.type.srid == 4326

    gist_indexes = [
        idx
        for idx in table.indexes
        if idx.dialect_options.get("postgresql", {}).get("using") == "gist"
        and [col.name for col in idx.columns] == ["location"]
    ]
    assert len(gist_indexes) == 1


def test_destinations_honest_unknowns_and_verification_separation() -> None:
    table = Destination.__table__

    fee_status_col = table.c.fee_status
    assert fee_status_col.nullable is False
    assert list(fee_status_col.type.enums) == ["free", "paid", "unknown"]
    assert fee_status_col.default.arg == FeeStatus.UNKNOWN

    fee_amount_col = table.c.fee_amount_lkr
    assert fee_amount_col.nullable is True
    assert isinstance(fee_amount_col.type, Numeric)
    assert fee_amount_col.type.precision == 10
    assert fee_amount_col.type.scale == 2

    for jsonb_name in ("opening_hours", "facilities", "accessibility"):
        col = table.c[jsonb_name]
        assert col.nullable is True
        assert isinstance(col.type, JSONB)

    verification_col = table.c.verification_status
    assert verification_col.nullable is False
    assert list(verification_col.type.enums) == ["pending", "verified", "rejected"]
    assert verification_col.default.arg == VerificationStatus.PENDING

    imported_at_col = table.c.imported_at
    assert imported_at_col.nullable is False
    assert isinstance(imported_at_col.type, DateTime)
    assert imported_at_col.type.timezone is True

    verified_at_col = table.c.verified_at
    assert verified_at_col.nullable is True
    assert isinstance(verified_at_col.type, DateTime)
    assert verified_at_col.type.timezone is True


def test_supporting_table_constraints_and_enums() -> None:
    dc_pk = [col.name for col in DestinationCategory.__table__.primary_key.columns]
    assert dc_pk == ["destination_id", "category_id"]

    job_table = DataImportJob.__table__
    assert list(job_table.c.status.type.enums) == ["queued", "running", "completed", "failed"]
    assert job_table.c.status.default.arg == ImportJobStatus.QUEUED
    assert job_table.c.completed_at.nullable is True

    rc_pk = [col.name for col in RouteCache.__table__.primary_key.columns]
    assert rc_pk == ["cache_key"]
    assert RouteCache.__table__.c.expires_at.nullable is False

    assert AuditLog.__table__.c.actor.nullable is False
    assert AuditLog.__table__.c.action.nullable is False
    assert DestinationPhoto.__table__.c.license.nullable is False
    assert Source.__table__.c.license.nullable is False

    for model in (Destination, Category, DestinationPhoto, Source, AuditLog, DataImportJob):
        id_col = model.__table__.c.id
        assert id_col.default is not None
        generated = id_col.default.arg(None)
        assert isinstance(generated, UUID)


def test_initial_categories_match_spec() -> None:
    expected_slugs = [
        "nature-waterfalls",
        "beaches",
        "historical-cultural",
        "religious-sites",
        "parks-recreation",
        "adventure",
        "restaurants-cafes",
        "museums-galleries",
    ]
    slugs = [c.slug for c in INITIAL_CATEGORIES]
    names = [c.name for c in INITIAL_CATEGORIES]

    assert len(INITIAL_CATEGORIES) == 8
    assert slugs == expected_slugs
    assert len(set(names)) == 8
    assert len(set(slugs)) == 8


def test_alembic_env_excludes_postgis_system_tables() -> None:
    env_path = Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    spec = importlib.util.spec_from_file_location("alembic_env", env_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.include_object(None, "spatial_ref_sys", "table", True, None) is False
    assert module.include_object(None, "geometry_columns", "table", True, None) is False
    assert module.include_object(None, "destinations", "table", True, None) is True


def test_settings_has_required_env_fields() -> None:
    cfg = Settings()
    assert cfg.DATABASE_URL.startswith("postgresql")
    assert cfg.REDIS_URL.startswith("redis://")
    assert cfg.MINIO_ENDPOINT.startswith("http")
    assert cfg.MINIO_BUCKET
    assert isinstance(cfg.ORS_API_KEY, str)
    assert cfg.ADMIN_API_KEY
