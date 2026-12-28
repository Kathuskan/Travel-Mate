from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.admin import get_admin_service
from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models.destination import Category, Destination
from app.models.enums import FeeStatus, ImportJobStatus, VerificationStatus
from app.models.operations import AuditLog, DataImportJob
from app.services.admin.service import AdminService

VALID_ADMIN_HEADERS = {"X-Admin-API-Key": settings.ADMIN_API_KEY}


def _mock_db() -> MagicMock:
    return MagicMock()


def test_admin_auth_rejects_missing_401_invalid_403_and_unconfigured_503() -> None:
    mock_session = _mock_db()
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    client = TestClient(app)

    try:
        # Missing header -> 401
        r_missing = client.get("/api/v1/admin/stats")
        assert r_missing.status_code == 401
        assert r_missing.json()["error_code"] == "ADMIN_AUTH_REQUIRED"
        assert "request_id" in r_missing.json()

        # Invalid key -> 403
        r_invalid = client.get(
            "/api/v1/admin/stats",
            headers={"X-Admin-API-Key": "definitely-wrong-key"},
        )
        assert r_invalid.status_code == 403
        assert r_invalid.json()["error_code"] == "ADMIN_AUTH_INVALID"

        # Unconfigured server key -> 503 (never fail open)
        with patch.object(settings, "ADMIN_API_KEY", ""):
            r_unconf = client.get(
                "/api/v1/admin/stats",
                headers={"X-Admin-API-Key": "any-key"},
            )
        assert r_unconf.status_code == 503
        assert r_unconf.json()["error_code"] == "ADMIN_AUTH_UNCONFIGURED"
    finally:
        app.dependency_overrides.clear()


def test_create_destination_creates_pending_record_and_audit_log() -> None:
    cat = Category(id=uuid4(), name="Parks & Recreation", slug="parks-recreation")
    added: list[object] = []

    mock_session = _mock_db()
    mock_session.scalars.return_value.all.return_value = [cat]
    mock_session.add.side_effect = added.append

    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_admin_service] = lambda: AdminService()

    client = TestClient(app)
    try:
        resp = client.post(
            "/api/v1/admin/destinations",
            headers=VALID_ADMIN_HEADERS,
            json={
                "name": "Kandy Lake",
                "district": "Kandy",
                "description": "Scenic lakeside walkway.",
                "latitude": 7.2914,
                "longitude": 80.6425,
                "categories": ["parks-recreation"],
                "fee_status": "free",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["name"] == "Kandy Lake"
        assert body["verification_status"] == "pending"
        assert body["verified_at"] is None
        assert body["imported_at"] is not None
        assert body["categories"] == ["parks-recreation"]

        audits = [obj for obj in added if isinstance(obj, AuditLog)]
        assert len(audits) == 1
        assert audits[0].action == "destination.create"
        assert audits[0].before_state is None
        assert audits[0].after_state["name"] == "Kandy Lake"
        assert audits[0].after_state["verified_at"] is None
        mock_session.commit.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_patch_destination_approval_sets_verified_at_preserves_imported_at_and_audits() -> None:
    dest_id = uuid4()
    original_imported_at = datetime(2026, 12, 1, 10, 0, 0, tzinfo=UTC)
    dest = Destination(
        id=dest_id,
        name="Bahirawakanda Vihara",
        district="Kandy",
        description="Hilltop temple.",
        location="POINT(80.6290 7.2909)",
        fee_status=FeeStatus.UNKNOWN,
        fee_amount_lkr=None,
        verification_status=VerificationStatus.PENDING,
        data_quality_score=0.5,
        imported_at=original_imported_at,
        verified_at=None,
    )
    dest.categories = []

    added: list[object] = []
    mock_session = _mock_db()
    row = MagicMock()
    row.__getitem__.side_effect = lambda idx: dest if idx == 0 else None
    row.latitude = 7.2909
    row.longitude = 80.6290
    mock_session.execute.return_value.first.return_value = row
    mock_session.add.side_effect = added.append

    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_admin_service] = lambda: AdminService()

    client = TestClient(app)
    try:
        resp = client.patch(
            f"/api/v1/admin/destinations/{dest_id}",
            headers=VALID_ADMIN_HEADERS,
            json={
                "verification_status": "verified",
                "description": "Reviewed description.",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["verification_status"] == "verified"
        assert body["verified_at"] is not None
        assert datetime.fromisoformat(body["imported_at"]) == original_imported_at
        assert dest.imported_at == original_imported_at

        audits = [obj for obj in added if isinstance(obj, AuditLog)]
        assert len(audits) == 1
        assert audits[0].action == "destination.approve"
        assert audits[0].actor == "admin-api-key"
        assert audits[0].before_state["verification_status"] == "pending"
        assert audits[0].before_state["verified_at"] is None
        assert audits[0].after_state["verification_status"] == "verified"
        assert audits[0].after_state["verified_at"] is not None
        assert audits[0].after_state["description"] == "Reviewed description."
    finally:
        app.dependency_overrides.clear()


def test_trigger_import_validates_region_creates_job_and_enqueues_celery() -> None:
    added: list[object] = []
    mock_session = _mock_db()
    mock_session.add.side_effect = added.append

    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_admin_service] = lambda: AdminService()

    client = TestClient(app)
    try:
        # Invalid region -> 422
        bad_resp = client.post(
            "/api/v1/admin/imports",
            headers=VALID_ADMIN_HEADERS,
            json={"region": "Colombo"},
        )
        assert bad_resp.status_code == 422
        assert bad_resp.json()["error_code"] == "VALIDATION_ERROR"

        # Valid region -> 202 + queued job + Celery .delay called
        with patch("app.services.admin.service.run_pilot_import.delay") as mock_delay:
            ok_resp = client.post(
                "/api/v1/admin/imports",
                headers=VALID_ADMIN_HEADERS,
                json={"region": "Kandy"},
            )
        assert ok_resp.status_code == 202
        body = ok_resp.json()
        assert body["region"] == "Kandy"
        assert body["status"] == "queued"
        mock_delay.assert_called_once()
        call_args = mock_delay.call_args.args
        assert call_args[0] == body["id"]
        assert call_args[1] == "Kandy"

        jobs = [obj for obj in added if isinstance(obj, DataImportJob)]
        assert len(jobs) == 1
        assert jobs[0].status == ImportJobStatus.QUEUED

        # GET /api/v1/admin/imports/{job_id}
        mock_session.get.return_value = jobs[0]
        get_resp = client.get(f"/api/v1/admin/imports/{jobs[0].id}", headers=VALID_ADMIN_HEADERS)
        assert get_resp.status_code == 200
        assert get_resp.json()["status"] == "queued"
    finally:
        app.dependency_overrides.clear()


def test_admin_stats_and_review_queue_and_audit_logs() -> None:
    mock_session = _mock_db()
    # Stats executes 5 scalar count queries: total, verified, pending, rejected, needs_updating
    mock_session.scalar.side_effect = [30, 18, 10, 2, 4]

    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_admin_service] = lambda: AdminService()

    client = TestClient(app)
    try:
        stats_resp = client.get("/api/v1/admin/stats", headers=VALID_ADMIN_HEADERS)
        assert stats_resp.status_code == 200
        assert stats_resp.json() == {
            "total": 30,
            "verified": 18,
            "pending": 10,
            "rejected": 2,
            "needs_updating": 4,
        }

        # Review queue filtered by status=pending and district=Galle
        now = datetime.now(UTC)
        dest = Destination(
            id=uuid4(),
            name="Galle Dutch Fort",
            district="Galle",
            description="Coastal fortress.",
            location="POINT(80.2170 6.0267)",
            fee_status=FeeStatus.FREE,
            fee_amount_lkr=None,
            verification_status=VerificationStatus.PENDING,
            data_quality_score=0.6,
            imported_at=now - timedelta(hours=2),
            verified_at=None,
        )
        dest.categories = []

        row = MagicMock()
        row.__getitem__.side_effect = lambda idx: dest if idx == 0 else None
        row.latitude = 6.0267
        row.longitude = 80.2170

        mock_session.scalar.side_effect = None
        mock_session.scalar.return_value = 1
        mock_session.execute.return_value.all.return_value = [row]

        queue_resp = client.get(
            "/api/v1/admin/review-queue",
            headers=VALID_ADMIN_HEADERS,
            params={"status": "pending", "district": "Galle", "limit": 10, "offset": 0},
        )
        assert queue_resp.status_code == 200
        q_body = queue_resp.json()
        assert q_body["total"] == 1
        assert len(q_body["items"]) == 1
        assert q_body["items"][0]["district"] == "Galle"
        assert q_body["items"][0]["verification_status"] == "pending"

        # Audit logs endpoint
        audit_row = AuditLog(
            id=uuid4(),
            actor="admin-api-key",
            action="destination.approve",
            entity_type="destination",
            entity_id=dest.id,
            before_state={"verification_status": "pending"},
            after_state={"verification_status": "verified"},
            created_at=now,
        )
        mock_session.scalar.return_value = 1
        mock_session.scalars.return_value.all.return_value = [audit_row]

        audit_resp = client.get(
            "/api/v1/admin/audit-logs",
            headers=VALID_ADMIN_HEADERS,
            params={"entity_id": str(dest.id)},
        )
        assert audit_resp.status_code == 200
        a_body = audit_resp.json()
        assert a_body["total"] == 1
        assert a_body["items"][0]["action"] == "destination.approve"
        assert a_body["items"][0]["entity_id"] == str(dest.id)
    finally:
        app.dependency_overrides.clear()
