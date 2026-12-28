import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipelines.cleaner import clean_records  # noqa: E402
from pipelines.deduplicator import find_potential_duplicates  # noqa: E402
from pipelines.publisher import PublishSummary, publish_records  # noqa: E402
from pipelines.validator import validate_records  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.storage import StorageClient  # noqa: E402
from app.models.enums import ImportJobStatus  # noqa: E402
from app.models.operations import DataImportJob  # noqa: E402
from app.workers.celery_app import celery_app  # noqa: E402

PublishFn = Callable[[Session, list[dict[str, Any]]], PublishSummary]


def execute_pilot_import(
    session: Session,
    job_id: str,
    region: str,
    file_path: str | Path,
    *,
    storage_client: StorageClient | None = None,
    publish_fn: PublishFn | None = None,
) -> dict[str, Any]:
    """Run the pilot ETL pipeline and track lifecycle state in data_import_jobs."""
    job_uuid = UUID(str(job_id))
    job = session.get(DataImportJob, job_uuid)
    if job is None:
        job = DataImportJob(
            id=job_uuid,
            region=region,
            status=ImportJobStatus.QUEUED,
            total_records=0,
            valid_records=0,
            duplicate_flags=0,
        )
        session.add(job)
        session.commit()

    job.status = ImportJobStatus.RUNNING
    session.commit()

    storage = storage_client or StorageClient()
    publisher = publish_fn or publish_records

    try:
        path = Path(file_path)
        archive_key = storage.archive_raw_import(path, region=region, job_id=str(job_uuid))

        raw_data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw_data, list):
            raise ValueError("Import JSON payload must be a list of destination objects.")

        if region.strip().lower() not in {"all", "pilot", ""}:
            target_region = region.strip().lower()
            raw_data = [
                rec
                for rec in raw_data
                if str(rec.get("district", "")).strip().lower() == target_region
            ]

        cleaned = clean_records(raw_data)
        validation = validate_records(cleaned)
        duplicates = find_potential_duplicates(validation.valid_records)

        publish_summary = publisher(session, validation.valid_records)

        job.total_records = len(cleaned)
        job.valid_records = len(validation.valid_records)
        job.duplicate_flags = len(duplicates)
        job.error_summary = {
            "archive_key": archive_key,
            "errors": [asdict(err) for err in validation.errors],
            "warnings": [asdict(warn) for warn in validation.warnings],
            "duplicates": [asdict(flag) for flag in duplicates],
            "published": asdict(publish_summary),
        }
        job.status = ImportJobStatus.COMPLETED
        job.completed_at = datetime.now(UTC)
        session.commit()

        return {
            "job_id": str(job.id),
            "region": job.region,
            "status": job.status.value,
            "total_records": job.total_records,
            "valid_records": job.valid_records,
            "duplicate_flags": job.duplicate_flags,
            "archive_key": archive_key,
        }
    except Exception as exc:
        session.rollback()
        job = session.get(DataImportJob, job_uuid) or job
        job.status = ImportJobStatus.FAILED
        job.error_summary = {"error": str(exc)}
        job.completed_at = datetime.now(UTC)
        session.add(job)
        session.commit()
        raise


@celery_app.task(name="app.workers.import_tasks.run_pilot_import")
def run_pilot_import(job_id: str, region: str, file_path: str) -> dict[str, Any]:
    with SessionLocal() as session:
        return execute_pilot_import(
            session=session,
            job_id=job_id,
            region=region,
            file_path=file_path,
        )
