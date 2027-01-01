import json
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.routes import get_routing_service
from app.core.db import get_db
from app.main import app
from app.models.operations import RouteCache
from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RoutingProviderError,
    TravelMode,
)
from app.services.routing.cache import DualLayerRouteCache, build_route_cache_key
from app.services.routing.mock_provider import MockRoutingProvider
from app.services.routing.ors_provider import OpenRouteServiceProvider
from app.services.routing.service import RoutingService


class FakeRedis:
    def __init__(self, *, fail_all: bool = False) -> None:
        self.store: dict[str, tuple[int, str]] = {}
        self.fail_all = fail_all

    def get(self, key: str) -> str | None:
        if self.fail_all:
            raise ConnectionError("Redis unavailable")
        item = self.store.get(key)
        return item[1] if item is not None else None

    def setex(self, key: str, ttl: int, value: str) -> None:
        if self.fail_all:
            raise ConnectionError("Redis unavailable")
        self.store[key] = (ttl, value)


def test_cache_key_rounds_origin_to_3dp() -> None:
    dest_id = UUID("11111111-1111-1111-1111-111111111111")
    key = build_route_cache_key(
        origin=Coordinate(lat=7.29361, lng=80.64134),
        destination_id=dest_id,
        travel_mode=TravelMode.DRIVING,
        provider="mock",
        data_ver="v1",
    )
    assert key == f"7.294,80.641:{dest_id}:driving:mock:v1"


def test_redis_hit_bypasses_db_and_provider() -> None:
    dest_id = uuid4()
    origin = Coordinate(lat=7.2936, lng=80.6413)
    dest = DestinationPoint(destination_id=dest_id, lat=7.2699, lng=80.5966)

    fake_redis = FakeRedis()
    cache_key = build_route_cache_key(origin, dest_id, TravelMode.WALKING, "mock")
    fake_redis.setex(
        cache_key,
        3600,
        json.dumps(
            {
                "destination_id": str(dest_id),
                "duration_seconds": 900,
                "distance_meters": 1200,
                "provider": "mock",
                "estimated_at": datetime.now(UTC).isoformat(),
            }
        ),
    )

    mock_session = MagicMock()
    mock_provider = MagicMock(spec=MockRoutingProvider)
    mock_provider.provider_name = "mock"

    cache = DualLayerRouteCache(redis_client=fake_redis)
    service = RoutingService(provider=mock_provider, cache=cache)

    result = service.estimate_for_destination(mock_session, origin, dest, TravelMode.WALKING)

    assert result.cached is True
    assert result.duration_seconds == 900
    assert result.distance_meters == 1200
    mock_session.scalars.assert_not_called()
    mock_provider.get_matrix.assert_not_called()


def test_postgres_cache_hit_bypasses_provider_and_warms_redis() -> None:
    dest_id = uuid4()
    origin = Coordinate(lat=7.2936, lng=80.6413)
    dest = DestinationPoint(destination_id=dest_id, lat=7.2699, lng=80.5966)
    cache_key = build_route_cache_key(origin, dest_id, TravelMode.CYCLING, "mock")

    fake_redis = FakeRedis()
    db_row = RouteCache(
        cache_key=cache_key,
        destination_id=dest_id,
        travel_mode=TravelMode.CYCLING.value,
        provider="mock",
        duration_seconds=1200,
        distance_meters=5200,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )

    mock_session = MagicMock()
    mock_session.scalars.return_value.all.return_value = [db_row]

    mock_provider = MagicMock(spec=MockRoutingProvider)
    mock_provider.provider_name = "mock"

    cache = DualLayerRouteCache(redis_client=fake_redis)
    service = RoutingService(provider=mock_provider, cache=cache)

    result = service.estimate_for_destination(mock_session, origin, dest, TravelMode.CYCLING)

    assert result.cached is True
    assert result.duration_seconds == 1200
    assert result.distance_meters == 5200
    mock_provider.get_matrix.assert_not_called()
    assert cache_key in fake_redis.store


def test_expired_cache_entry_refetches_from_provider() -> None:
    dest_id = uuid4()
    origin = Coordinate(lat=7.2936, lng=80.6413)
    dest = DestinationPoint(destination_id=dest_id, lat=7.2699, lng=80.5966)
    cache_key = build_route_cache_key(origin, dest_id, TravelMode.DRIVING, "mock")

    fake_redis = FakeRedis()
    expired_row = RouteCache(
        cache_key=cache_key,
        destination_id=dest_id,
        travel_mode=TravelMode.DRIVING.value,
        provider="mock",
        duration_seconds=9999,
        distance_meters=99999,
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    )

    mock_session = MagicMock()
    mock_session.scalars.return_value.all.return_value = [expired_row]

    provider = MockRoutingProvider(custom_estimates={dest_id: (720, 6400)})
    cache = DualLayerRouteCache(redis_client=fake_redis)
    service = RoutingService(provider=provider, cache=cache)

    result = service.estimate_for_destination(mock_session, origin, dest, TravelMode.DRIVING)

    assert result.cached is False
    assert result.duration_seconds == 720
    assert result.distance_meters == 6400
    mock_session.merge.assert_called_once()
    mock_session.commit.assert_called_once()
    assert cache_key in fake_redis.store


def test_redis_unavailable_falls_back_gracefully() -> None:
    dest_id = uuid4()
    origin = Coordinate(lat=7.2936, lng=80.6413)
    dest = DestinationPoint(destination_id=dest_id, lat=7.2699, lng=80.5966)

    broken_redis = FakeRedis(fail_all=True)
    mock_session = MagicMock()
    mock_session.scalars.return_value.all.return_value = []

    provider = MockRoutingProvider(custom_estimates={dest_id: (600, 4800)})
    cache = DualLayerRouteCache(redis_client=broken_redis)
    service = RoutingService(provider=provider, cache=cache)

    result = service.estimate_for_destination(mock_session, origin, dest, TravelMode.DRIVING)

    assert result.cached is False
    assert result.duration_seconds == 600
    assert result.distance_meters == 4800
    mock_session.merge.assert_called_once()


def test_ors_provider_parses_matrix_payload_via_mock_transport() -> None:
    dest_a = DestinationPoint(destination_id=uuid4(), lat=7.2699, lng=80.5966)
    dest_b = DestinationPoint(destination_id=uuid4(), lat=7.2989, lng=80.6426)
    origin = Coordinate(lat=7.2936, lng=80.6413)

    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "durations": [[845.4, 312.2]],
                "distances": [[6250.7, 1420.1]],
            },
        )

    provider = OpenRouteServiceProvider(
        api_key="test-ors-key",
        base_url="https://api.openrouteservice.org",
        transport=httpx.MockTransport(handler),
    )

    estimates = provider.get_matrix(origin, [dest_a, dest_b], TravelMode.DRIVING)

    assert captured["url"] == "https://api.openrouteservice.org/v2/matrix/driving-car"
    assert captured["auth"] == "test-ors-key"
    assert estimates[dest_a.destination_id].duration_seconds == 845
    assert estimates[dest_a.destination_id].distance_meters == 6251
    assert estimates[dest_b.destination_id].duration_seconds == 312
    assert estimates[dest_b.destination_id].distance_meters == 1420
    assert estimates[dest_a.destination_id].provider == "openrouteservice"


def test_ors_provider_handles_timeout_and_invalid_key_without_retries() -> None:
    dest = DestinationPoint(destination_id=uuid4(), lat=7.2699, lng=80.5966)
    origin = Coordinate(lat=7.2936, lng=80.6413)

    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_provider = OpenRouteServiceProvider(
        api_key="test-key",
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(RoutingProviderError) as timeout_exc:
        timeout_provider.get_matrix(origin, [dest], TravelMode.WALKING)
    assert timeout_exc.value.error_code == "ROUTING_TIMEOUT"

    call_count = 0

    def auth_error_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(401, json={"error": "Unauthorized"})

    auth_provider = OpenRouteServiceProvider(
        api_key="invalid-key",
        transport=httpx.MockTransport(auth_error_handler),
    )
    with pytest.raises(RoutingProviderError) as auth_exc:
        auth_provider.get_matrix(origin, [dest], TravelMode.CYCLING)
    assert auth_exc.value.error_code == "ROUTING_AUTH_ERROR"
    assert auth_exc.value.retryable is False
    assert call_count == 1


def test_route_estimate_endpoint_success_timeout_404_and_validation() -> None:
    dest_id = uuid4()
    dest_point = DestinationPoint(destination_id=dest_id, lat=7.2699, lng=80.5966)
    mock_session = MagicMock()
    mock_session.scalars.return_value.all.return_value = []

    def override_db():
        yield mock_session

    # 1. Success response
    ok_service = RoutingService(
        provider=MockRoutingProvider(custom_estimates={dest_id: (900, 5400)}),
        cache=DualLayerRouteCache(redis_client=FakeRedis()),
    )
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_routing_service] = lambda: ok_service

    client = TestClient(app)
    try:
        with patch("app.api.v1.routes.get_destination_point", return_value=dest_point):
            resp = client.post(
                "/api/v1/routes/estimate",
                json={
                    "origin_lat": 7.2936,
                    "origin_lng": 80.6413,
                    "destination_id": str(dest_id),
                    "travel_mode": "driving",
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["duration_minutes"] == 15.0
        assert body["route_distance_km"] == 5.4
        assert body["provider"] == "mock"
        assert body["cached"] is False
        assert "estimated_at" in body

        # 2. Provider timeout -> HTTP 503 with structured error and NO fabricated duration
        timeout_service = RoutingService(
            provider=MockRoutingProvider(simulate_timeout=True),
            cache=DualLayerRouteCache(redis_client=FakeRedis()),
        )
        app.dependency_overrides[get_routing_service] = lambda: timeout_service
        with patch("app.api.v1.routes.get_destination_point", return_value=dest_point):
            err_resp = client.post(
                "/api/v1/routes/estimate",
                json={
                    "origin_lat": 7.2936,
                    "origin_lng": 80.6413,
                    "destination_id": str(dest_id),
                    "travel_mode": "driving",
                },
            )
        assert err_resp.status_code == 503
        err_body = err_resp.json()
        assert err_body["error_code"] == "ROUTING_TIMEOUT"
        assert "message" in err_body
        assert "request_id" in err_body
        assert "duration_minutes" not in err_body

        # 3. Missing destination -> HTTP 404 with structured error
        with patch("app.api.v1.routes.get_destination_point", return_value=None):
            not_found_resp = client.post(
                "/api/v1/routes/estimate",
                json={
                    "origin_lat": 7.2936,
                    "origin_lng": 80.6413,
                    "destination_id": str(uuid4()),
                    "travel_mode": "walking",
                },
            )
        assert not_found_resp.status_code == 404
        nf_body = not_found_resp.json()
        assert nf_body["error_code"] == "DESTINATION_NOT_FOUND"
        assert "request_id" in nf_body

        # 4. Invalid travel_mode / coordinates -> HTTP 422 with structured error
        bad_resp = client.post(
            "/api/v1/routes/estimate",
            json={
                "origin_lat": 99.0,
                "origin_lng": 80.6413,
                "destination_id": str(dest_id),
                "travel_mode": "flying",
            },
        )
        assert bad_resp.status_code == 422
        bad_body = bad_resp.json()
        assert bad_body["error_code"] == "VALIDATION_ERROR"
        assert "request_id" in bad_body
    finally:
        app.dependency_overrides.clear()
