import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipelines.cleaner import clean_record, clean_records  # noqa: E402
from pipelines.deduplicator import find_potential_duplicates  # noqa: E402
from pipelines.publisher import PublishSummary, publish_records  # noqa: E402
from pipelines.validator import validate_records  # noqa: E402

from app.core.storage import StorageClient  # noqa: E402
from app.models.destination import (  # noqa: E402
    Category,
    Destination,
    DestinationCategory,
    Source,
)
from app.models.enums import FeeStatus, ImportJobStatus, VerificationStatus  # noqa: E402
from app.models.operations import DataImportJob  # noqa: E402
from app.workers.import_tasks import execute_pilot_import, run_pilot_import  # noqa: E402

PILOT_JSON_PATH = REPO_ROOT / "data" / "reference" / "pilot_destinations.json"


def _make_base_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "name": "Royal Botanical Gardens",
        "district": "Kandy",
        "description": "Botanical garden in Peradeniya.",
        "lat": 7.2699,
        "lng": 80.5966,
        "categories": ["parks-recreation"],
        "fee_status": "paid",
        "fee_amount_lkr": None,
        "opening_hours": None,
        "facilities": ["parking"],
        "accessibility": None,
        "seasonal_info": None,
        "contact_info": None,
        "verification_status": "pending",
        "source_name": "OpenStreetMap",
        "source_url": "https://www.openstreetmap.org",
        "license": "ODbL-1.0",
    }
    record.update(overrides)
    return record


def test_pilot_destinations_dataset_is_complete_and_valid() -> None:
    raw = json.loads(PILOT_JSON_PATH.read_text(encoding="utf-8"))
    assert len(raw) == 30

    district_counts = Counter(item["district"] for item in raw)
    assert district_counts == {"Kandy": 10, "Nuwara Eliya": 10, "Galle": 10}

    cleaned = clean_records(raw)
    validation = validate_records(cleaned)
    assert len(validation.invalid_records) == 0
    assert len(validation.errors) == 0
    assert len(validation.warnings) == 0
    assert len(validation.valid_records) == 30

    duplicates = find_potential_duplicates(validation.valid_records)
    assert duplicates == []

    for rec in validation.valid_records:
        assert rec["verification_status"] == "pending"
        assert rec["verified_at"] is None
        if rec["fee_status"] == "unknown":
            assert rec["fee_amount_lkr"] is None


def test_validator_rejects_invalid_coords_negative_fees_missing_fields_and_bad_category() -> None:
    records = clean_records(
        [
            _make_base_record(name="Bad Lat", lat=95.0, lng=80.6),
            _make_base_record(name="Bad Lng", lat=7.2, lng=200.0),
            _make_base_record(name="Negative Fee", fee_status="paid", fee_amount_lkr=-500),
            _make_base_record(name="", district="", source_name="", license=""),
            _make_base_record(name="Bad Category", categories=["nonexistent-slug"]),
            _make_base_record(name="Outside Sri Lanka", lat=48.8566, lng=2.3522),
        ]
    )

    result = validate_records(records)
    assert len(result.invalid_records) == 5
    assert len(result.valid_records) == 1
    assert result.valid_records[0]["name"] == "Outside Sri Lanka"
    assert len(result.warnings) == 1
    assert result.warnings[0].field == "location"

    error_fields = {err.field for err in result.errors}
    expected_error_fields = {
        "lat",
        "lng",
        "fee_amount_lkr",
        "name",
        "district",
        "source_name",
        "license",
        "categories",
    }
    assert expected_error_fields <= error_fields


def test_honest_unknowns_preserved_in_cleaner_and_validator() -> None:
    missing_fee = clean_record(_make_base_record(fee_status=None, fee_amount_lkr=None))
    assert missing_fee["fee_status"] == "unknown"
    assert missing_fee["fee_amount_lkr"] is None

    unclear_fee = clean_record(_make_base_record(fee_status="maybe", fee_amount_lkr=""))
    assert unclear_fee["fee_status"] == "unknown"
    assert unclear_fee["fee_amount_lkr"] is None

    zero_for_unknown = clean_record(_make_base_record(fee_status="unknown", fee_amount_lkr=0))
    validation = validate_records([zero_for_unknown])
    assert len(validation.invalid_records) == 1
    assert any(err.field == "fee_amount_lkr" for err in validation.errors)


def test_deduplicator_flags_near_duplicates_without_auto_merging() -> None:
    records = clean_records(
        [
            _make_base_record(name="Royal Botanical Garden", lat=7.2699, lng=80.5966),
            _make_base_record(name="Royal Botanical Gardens", lat=7.2708, lng=80.5972),
            _make_base_record(name="Temple of the Sacred Tooth Relic", lat=7.2936, lng=80.6413),
        ]
    )

    flags = find_potential_duplicates(records)
    assert len(flags) == 1
    assert flags[0].index_a == 0
    assert flags[0].index_b == 1
    assert flags[0].distance_meters <= 250.0
    assert flags[0].name_similarity >= 0.78
    # Records list is untouched (never auto-merged)
    assert len(records) == 3


def test_storage_client_archives_raw_import_with_mocked_s3(tmp_path: Path) -> None:
    sample_file = tmp_path / "pilot.json"
    sample_file.write_text("[]", encoding="utf-8")

    mock_s3 = MagicMock()
    mock_s3.head_bucket.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not Found"}},
        "HeadBucket",
    )

    storage = StorageClient(bucket="travel-mate-test", s3_client=mock_s3)
    key = storage.archive_raw_import(sample_file, region="Nuwara Eliya", job_id="job-123")

    assert key == "raw-imports/nuwara-eliya/job-123/pilot.json"
    mock_s3.create_bucket.assert_called_once_with(Bucket="travel-mate-test")
    mock_s3.put_object.assert_called_once_with(
        Bucket="travel-mate-test",
        Key=key,
        Body=b"[]",
        ContentType="application/json",
    )


def test_publisher_enforces_verification_separation() -> None:
    cat = Category(id=uuid4(), name="Parks & Recreation", slug="parks-recreation")
    mock_session = MagicMock()
    mock_session.scalars.return_value.all.return_value = [cat]

    added_objects: list[object] = []
    mock_session.add.side_effect = added_objects.append

    record = clean_record(_make_base_record(fee_status="unknown", fee_amount_lkr=None))
    summary = publish_records(mock_session, [record])

    assert summary == PublishSummary(
        inserted_destinations=1,
        linked_categories=1,
        inserted_sources=1,
    )
    destinations = [obj for obj in added_objects if isinstance(obj, Destination)]
    links = [obj for obj in added_objects if isinstance(obj, DestinationCategory)]
    sources = [obj for obj in added_objects if isinstance(obj, Source)]

    assert len(destinations) == 1
    assert len(links) == 1
    assert len(sources) == 1
    assert destinations[0].verification_status == VerificationStatus.PENDING
    assert destinations[0].verified_at is None
    assert destinations[0].imported_at is not None
    assert destinations[0].fee_status == FeeStatus.UNKNOWN
    assert destinations[0].fee_amount_lkr is None
    mock_session.commit.assert_called_once()


def test_execute_pilot_import_lifecycle_and_celery_task(tmp_path: Path) -> None:
    payload = [
        _make_base_record(name="Royal Botanical Garden", lat=7.2699, lng=80.5966),
        _make_base_record(name="Royal Botanical Gardens", lat=7.2705, lng=80.5970),
        _make_base_record(name="Invalid Coord", lat=99.0, lng=80.6),
    ]
    import_file = tmp_path / "kandy_import.json"
    import_file.write_text(json.dumps(payload), encoding="utf-8")

    job_id = str(uuid4())
    job = DataImportJob(
        id=uuid4(),
        region="Kandy",
        status=ImportJobStatus.QUEUED,
        total_records=0,
        valid_records=0,
        duplicate_flags=0,
    )

    mock_session = MagicMock()
    mock_session.get.return_value = job

    mock_storage = MagicMock(spec=StorageClient)
    mock_storage.archive_raw_import.return_value = f"raw-imports/kandy/{job_id}/kandy_import.json"

    mock_publish = MagicMock(
        return_value=PublishSummary(
            inserted_destinations=2,
            linked_categories=2,
            inserted_sources=2,
        )
    )

    result = execute_pilot_import(
        session=mock_session,
        job_id=job_id,
        region="Kandy",
        file_path=import_file,
        storage_client=mock_storage,
        publish_fn=mock_publish,
    )

    assert result["status"] == "completed"
    assert result["total_records"] == 3
    assert result["valid_records"] == 2
    assert result["duplicate_flags"] == 1
    assert job.status == ImportJobStatus.COMPLETED
    assert job.completed_at is not None
    assert job.error_summary is not None
    assert job.error_summary["archive_key"] == f"raw-imports/kandy/{job_id}/kandy_import.json"
    mock_storage.archive_raw_import.assert_called_once()
    mock_publish.assert_called_once()

    # Verify Celery task wrapper delegates to execute_pilot_import
    with (
        patch("app.workers.import_tasks.SessionLocal") as mock_session_local,
        patch("app.workers.import_tasks.execute_pilot_import", return_value=result) as mock_exec,
    ):
        mock_session_local.return_value.__enter__.return_value = mock_session
        task_result = run_pilot_import(job_id, "Kandy", str(import_file))
        assert task_result == result
        mock_exec.assert_called_once()


def test_execute_pilot_import_marks_job_failed_on_error(tmp_path: Path) -> None:
    missing_file = tmp_path / "does_not_exist.json"
    job_id = str(uuid4())
    job = DataImportJob(
        id=uuid4(),
        region="Galle",
        status=ImportJobStatus.QUEUED,
        total_records=0,
        valid_records=0,
        duplicate_flags=0,
    )

    mock_session = MagicMock()
    mock_session.get.return_value = job
    mock_storage = MagicMock(spec=StorageClient)
    mock_storage.archive_raw_import.side_effect = FileNotFoundError("File not found")

    with pytest.raises(FileNotFoundError):
        execute_pilot_import(
            session=mock_session,
            job_id=job_id,
            region="Galle",
            file_path=missing_file,
            storage_client=mock_storage,
        )

    assert job.status == ImportJobStatus.FAILED
    assert job.completed_at is not None
    assert "File not found" in job.error_summary["error"]
