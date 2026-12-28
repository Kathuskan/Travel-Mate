from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.api.v1.search import get_destination_repo, get_search_service
from app.core.db import get_db
from app.main import app
from app.models.destination import Category, Destination, DestinationPhoto, Source
from app.models.enums import FeeStatus, VerificationStatus
from app.repositories.destination_repo import (
    DestinationCandidate,
    DestinationRepository,
    FeeFilterType,
)
from app.services.recommendations.ranking import compute_ranking_score
from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RouteEstimate,
    RoutingProvider,
    TravelMode,
)
from app.services.routing.cache import DualLayerRouteCache
from app.services.routing.mock_provider import MockRoutingProvider
from app.services.routing.service import RoutingService
from app.services.search.service import SearchService


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.store.get(key)

    def setex(self, key: str, _ttl: int, value: str) -> None:
        self.store[key] = value


class PartialRoutingProvider(RoutingProvider):
    """Returns route estimates only for a subset of destinations."""

    def __init__(self, estimates: dict[UUID, tuple[int, int]]) -> None:
        self._estimates = estimates

    @property
    def provider_name(self) -> str:
        return "mock-partial"

    def get_matrix(
        self,
        origin: Coordinate,
        destinations: list[DestinationPoint],
        travel_mode: TravelMode,
    ) -> dict[UUID, RouteEstimate]:
        now = datetime.now(UTC)
        results: dict[UUID, RouteEstimate] = {}
        for dest in destinations:
            if dest.destination_id in self._estimates:
                dur, dist = self._estimates[dest.destination_id]
                results[dest.destination_id] = RouteEstimate(
                    destination_id=dest.destination_id,
                    duration_seconds=dur,
                    distance_meters=dist,
                    provider=self.provider_name,
                    estimated_at=now,
                    cached=False,
                )
        return results


def _candidate(
    *,
    name: str,
    distance_km: float = 5.0,
    categories: list[str] | None = None,
    category_names: list[str] | None = None,
    fee_status: FeeStatus = FeeStatus.FREE,
    fee_amount_lkr: Decimal | None = None,
    verification_status: VerificationStatus = VerificationStatus.VERIFIED,
    verified_at: datetime | None = None,
    data_quality_score: float = 0.8,
) -> DestinationCandidate:
    return DestinationCandidate(
        id=uuid4(),
        name=name,
        district="Kandy",
        description=f"Verified description for {name}",
        latitude=7.29,
        longitude=80.64,
        route_latitude=7.29,
        route_longitude=80.64,
        distance_km=distance_km,
        categories=categories or ["nature-waterfalls"],
        category_names=category_names or ["Nature & Waterfalls"],
        fee_status=fee_status,
        fee_amount_lkr=fee_amount_lkr,
        verification_status=verification_status,
        verified_at=verified_at or datetime.now(UTC) - timedelta(days=5),
        data_quality_score=data_quality_score,
    )


def _mock_db_session() -> MagicMock:
    session = MagicMock()
    session.scalars.return_value.all.return_value = []
    return session


def test_repository_sql_enforces_postgis_verified_and_strict_fee_filters() -> None:
    repo = DestinationRepository()
    stmt = repo.build_candidate_query(
        latitude=7.2936,
        longitude=80.6413,
        radius_km=10.0,
        fee_type=FeeFilterType.FREE,
        categories=["nature-waterfalls", "beaches"],
        keyword="falls",
    )
    compiled = str(
        stmt.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )

    assert "ST_DWithin" in compiled
    assert "ST_Distance" in compiled
    assert "destinations.verification_status = 'verified'" in compiled
    assert "destinations.fee_status = 'free'" in compiled
    assert "'unknown'" not in compiled
    assert "nature-waterfalls" in compiled and "beaches" in compiled
    assert "ILIKE" in compiled


def test_8km_35min_cycling_place_excluded_from_30min_search() -> None:
    too_slow = _candidate(name="Steep Hilltop", distance_km=8.0)
    within_limit = _candidate(name="Lakeside Path", distance_km=6.0)

    mock_repo = MagicMock(spec=DestinationRepository)
    mock_repo.find_candidates.return_value = [too_slow, within_limit]

    provider = MockRoutingProvider(
        custom_estimates={
            too_slow.id: (35 * 60, 8000),  # 35 minutes -> MUST be excluded
            within_limit.id: (20 * 60, 6000),  # 20 minutes -> MUST be included
        }
    )
    service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=provider,
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )

    mock_session = _mock_db_session()
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: service

    client = TestClient(app)
    try:
        resp = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "max_travel_minutes": 30,
                "travel_mode": "cycling",
                "fee_type": "free",
                "categories": ["nature-waterfalls"],
                "limit": 20,
                "offset": 0,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["completeness"] == "complete"
        assert body["total"] == 1
        assert len(body["results"]) == 1
        item = body["results"][0]
        assert item["id"] == str(within_limit.id)
        assert item["travel_minutes"] == 20.0
        assert any("10 km radius" in r for r in item["match_reasons"])
        assert any("20 min by cycling" in r and "30 min limit" in r for r in item["match_reasons"])
        assert any("Matches Nature & Waterfalls" in r for r in item["match_reasons"])
        assert "Free entrance" in item["match_reasons"]
    finally:
        app.dependency_overrides.clear()


def test_unknown_fee_never_matches_free_and_unverified_never_appear() -> None:
    free_verified = _candidate(name="Verified Free Park", fee_status=FeeStatus.FREE)
    unknown_fee = _candidate(name="Unknown Fee Temple", fee_status=FeeStatus.UNKNOWN)
    pending_place = _candidate(
        name="Pending Spot",
        fee_status=FeeStatus.FREE,
        verification_status=VerificationStatus.PENDING,
    )
    rejected_place = _candidate(
        name="Rejected Spot",
        fee_status=FeeStatus.FREE,
        verification_status=VerificationStatus.REJECTED,
    )

    mock_repo = MagicMock(spec=DestinationRepository)
    mock_repo.find_candidates.return_value = [
        free_verified,
        unknown_fee,
        pending_place,
        rejected_place,
    ]
    mock_repo.get_verified_by_id.return_value = None

    provider = MockRoutingProvider(custom_estimates={free_verified.id: (600, 3000)})
    service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=provider,
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )

    mock_session = _mock_db_session()
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: service
    app.dependency_overrides[get_destination_repo] = lambda: mock_repo

    client = TestClient(app)
    try:
        resp = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "travel_mode": "driving",
                "fee_type": "free",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert [r["name"] for r in body["results"]] == ["Verified Free Park"]

        # Unverified destination detail returns 404
        detail_resp = client.get(f"/api/v1/destinations/{pending_place.id}")
        assert detail_resp.status_code == 404
        assert detail_resp.json()["error_code"] == "DESTINATION_NOT_FOUND"
    finally:
        app.dependency_overrides.clear()


def test_routing_failure_and_partial_never_fabricate_durations() -> None:
    place_a = _candidate(name="Place A")
    place_b = _candidate(name="Place B")

    mock_repo = MagicMock(spec=DestinationRepository)
    mock_repo.find_candidates.return_value = [place_a, place_b]
    mock_session = _mock_db_session()

    # 1. Total routing timeout without max_travel_minutes -> unavailable + travel_minutes=None
    timeout_service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=MockRoutingProvider(simulate_timeout=True),
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: timeout_service

    client = TestClient(app)
    try:
        resp = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "travel_mode": "driving",
                "fee_type": "both",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["completeness"] == "unavailable"
        assert body["routing_error"] is not None
        assert all(r["travel_minutes"] is None for r in body["results"])
        assert all(
            not any("Estimated" in reason for reason in r["match_reasons"])
            for r in body["results"]
        )

        # 2. Total routing timeout WITH max_travel_minutes -> unavailable + empty results
        resp_strict = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "max_travel_minutes": 30,
                "travel_mode": "driving",
                "fee_type": "both",
            },
        )
        assert resp_strict.status_code == 200
        strict_body = resp_strict.json()
        assert strict_body["completeness"] == "unavailable"
        assert strict_body["total"] == 0
        assert strict_body["results"] == []
        assert strict_body["suggestions"]

        # 3. Partial routing -> completeness="partial", missing route has travel_minutes=None
        partial_service = SearchService(
            repo=mock_repo,
            routing_service=RoutingService(
                provider=PartialRoutingProvider({place_a.id: (600, 3000)}),
                cache=DualLayerRouteCache(redis_client=FakeRedis()),
            ),
        )
        app.dependency_overrides[get_search_service] = lambda: partial_service
        resp_partial = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "travel_mode": "driving",
                "fee_type": "both",
            },
        )
        assert resp_partial.status_code == 200
        partial_body = resp_partial.json()
        assert partial_body["completeness"] == "partial"
        by_id = {r["id"]: r for r in partial_body["results"]}
        assert by_id[str(place_a.id)]["travel_minutes"] == 10.0
        assert by_id[str(place_b.id)]["travel_minutes"] is None
    finally:
        app.dependency_overrides.clear()


def test_empty_result_returns_suggestions_and_never_relaxes_filters() -> None:
    mock_repo = MagicMock(spec=DestinationRepository)
    mock_repo.find_candidates.return_value = []
    mock_session = _mock_db_session()

    service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=MockRoutingProvider(),
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: service

    client = TestClient(app)
    try:
        resp = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 5,
                "max_travel_minutes": 15,
                "travel_mode": "walking",
                "fee_type": "free",
                "categories": ["beaches"],
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["results"] == []
        assert body["suggestions"] is not None
        assert len(body["suggestions"]) >= 3
        assert any("radius" in s.lower() for s in body["suggestions"])
        assert any("both" in s.lower() for s in body["suggestions"])
    finally:
        app.dependency_overrides.clear()


def test_ranking_sorts_descending_and_paginates_after_ranking() -> None:
    now = datetime.now(UTC)
    best = _candidate(
        name="Best Place",
        distance_km=2.0,
        data_quality_score=1.0,
        verified_at=now - timedelta(days=1),
    )
    middle = _candidate(
        name="Middle Place",
        distance_km=5.0,
        data_quality_score=0.6,
        verified_at=now - timedelta(days=100),
    )
    lowest = _candidate(
        name="Lowest Place",
        distance_km=8.0,
        data_quality_score=0.2,
        verified_at=now - timedelta(days=300),
    )

    mock_repo = MagicMock(spec=DestinationRepository)
    # Intentionally unsorted input order
    mock_repo.find_candidates.return_value = [lowest, best, middle]
    mock_session = _mock_db_session()

    provider = MockRoutingProvider(
        custom_estimates={
            best.id: (5 * 60, 2000),
            middle.id: (15 * 60, 5000),
            lowest.id: (25 * 60, 8000),
        }
    )
    service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=provider,
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )
    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: service

    # Direct formula check
    s_best = compute_ranking_score(
        travel_minutes=5,
        max_travel_minutes=30,
        destination_categories=["nature-waterfalls"],
        requested_categories=["nature-waterfalls"],
        data_quality_score=1.0,
        verified_at=best.verified_at,
        now=now,
    )
    s_lowest = compute_ranking_score(
        travel_minutes=25,
        max_travel_minutes=30,
        destination_categories=["nature-waterfalls"],
        requested_categories=["nature-waterfalls"],
        data_quality_score=0.2,
        verified_at=lowest.verified_at,
        now=now,
    )
    assert s_best > s_lowest

    client = TestClient(app)
    try:
        # Page 2 (offset=1, limit=1) should return "Middle Place" with total=3
        resp = client.post(
            "/api/v1/search",
            json={
                "latitude": 7.2936,
                "longitude": 80.6413,
                "radius_km": 10,
                "max_travel_minutes": 30,
                "travel_mode": "driving",
                "fee_type": "both",
                "categories": ["nature-waterfalls"],
                "limit": 1,
                "offset": 1,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 3
        assert body["limit"] == 1
        assert body["offset"] == 1
        assert len(body["results"]) == 1
        assert body["results"][0]["name"] == "Middle Place"
    finally:
        app.dependency_overrides.clear()


def test_nearby_defaults_categories_and_destination_detail_endpoints() -> None:
    cat = Category(id=uuid4(), name="Beaches", slug="beaches", parent_id=None)
    dest_id = uuid4()
    now = datetime.now(UTC)

    dest = Destination(
        id=dest_id,
        name="Unawatuna Beach",
        district="Galle",
        description="Crescent bay in Galle.",
        location="POINT(80.2494 6.0100)",
        fee_status=FeeStatus.FREE,
        fee_amount_lkr=None,
        opening_hours=None,
        facilities=["parking"],
        accessibility=None,
        seasonal_info=None,
        contact_info=None,
        verification_status=VerificationStatus.VERIFIED,
        data_quality_score=0.75,
        imported_at=now - timedelta(days=2),
        verified_at=now - timedelta(days=1),
    )
    dest.categories = [cat]
    dest.photos = [
        DestinationPhoto(
            id=uuid4(),
            destination_id=dest_id,
            object_key=None,
            source_url="https://example.com/photo.jpg",
            license="CC-BY-SA-4.0",
            attribution="Pilot Contributor",
        )
    ]
    dest.sources = [
        Source(
            id=uuid4(),
            destination_id=dest_id,
            source_name="OpenStreetMap",
            source_url="https://www.openstreetmap.org",
            license="ODbL-1.0",
            observed_at=now,
        )
    ]

    nearby_candidate = _candidate(name="Unawatuna Beach", distance_km=3.5, categories=["beaches"])
    mock_repo = MagicMock(spec=DestinationRepository)
    mock_repo.find_candidates.return_value = [nearby_candidate]
    mock_repo.list_categories.return_value = [cat]
    mock_repo.get_verified_by_id.return_value = (dest, 6.01, 80.2494)

    mock_session = _mock_db_session()
    service = SearchService(
        repo=mock_repo,
        routing_service=RoutingService(
            provider=MockRoutingProvider(custom_estimates={nearby_candidate.id: (480, 4200)}),
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        ),
    )

    app.dependency_overrides[get_db] = lambda: (yield mock_session)
    app.dependency_overrides[get_search_service] = lambda: service
    app.dependency_overrides[get_destination_repo] = lambda: mock_repo

    client = TestClient(app)
    try:
        # GET /api/v1/nearby defaults to radius_km=10, travel_mode=driving
        nearby_resp = client.get("/api/v1/nearby", params={"latitude": 6.02, "longitude": 80.22})
        assert nearby_resp.status_code == 200
        assert nearby_resp.json()["total"] == 1
        assert mock_repo.find_candidates.call_args.kwargs["radius_km"] == 10.0
        assert mock_repo.find_candidates.call_args.kwargs["fee_type"] == FeeFilterType.BOTH

        # GET /api/v1/categories
        cat_resp = client.get("/api/v1/categories")
        assert cat_resp.status_code == 200
        assert cat_resp.json() == [
            {"id": str(cat.id), "name": "Beaches", "slug": "beaches", "parent_id": None}
        ]

        # GET /api/v1/destinations/{id}
        detail_resp = client.get(f"/api/v1/destinations/{dest_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert detail["name"] == "Unawatuna Beach"
        assert detail["verification_status"] == "verified"
        assert len(detail["photos"]) == 1
        assert len(detail["sources"]) == 1
    finally:
        app.dependency_overrides.clear()
