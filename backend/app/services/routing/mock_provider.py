import math
from datetime import UTC, datetime
from uuid import UUID

from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RouteEstimate,
    RoutingProvider,
    RoutingProviderError,
    TravelMode,
)

EARTH_RADIUS_METERS = 6_371_000.0
ROAD_DETOUR_FACTOR = 1.25

# Realistic average speeds in meters per second
MODE_SPEEDS_MPS: dict[TravelMode, float] = {
    TravelMode.WALKING: 4.5 * 1000.0 / 3600.0,
    TravelMode.CYCLING: 15.0 * 1000.0 / 3600.0,
    TravelMode.DRIVING: 35.0 * 1000.0 / 3600.0,
}


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_METERS * c


class MockRoutingProvider(RoutingProvider):
    """Deterministic Haversine-based routing provider for tests and local dev."""

    def __init__(
        self,
        *,
        simulate_timeout: bool = False,
        fail_with: RoutingProviderError | None = None,
        custom_estimates: dict[UUID, tuple[int, int]] | None = None,
    ) -> None:
        self._simulate_timeout = simulate_timeout
        self._fail_with = fail_with
        self._custom_estimates = custom_estimates or {}

    @property
    def provider_name(self) -> str:
        return "mock"

    def get_matrix(
        self,
        origin: Coordinate,
        destinations: list[DestinationPoint],
        travel_mode: TravelMode,
    ) -> dict[UUID, RouteEstimate]:
        if self._fail_with is not None:
            raise self._fail_with

        if self._simulate_timeout:
            raise RoutingProviderError(
                "Mock routing provider timed out.",
                provider=self.provider_name,
                error_code="ROUTING_TIMEOUT",
                retryable=True,
            )

        if not destinations:
            return {}

        speed_mps = MODE_SPEEDS_MPS[travel_mode]
        now = datetime.now(UTC)
        results: dict[UUID, RouteEstimate] = {}

        for dest in destinations:
            if dest.destination_id in self._custom_estimates:
                duration_seconds, distance_meters = self._custom_estimates[dest.destination_id]
            else:
                straight_m = _haversine_meters(origin.lat, origin.lng, dest.lat, dest.lng)
                if straight_m == 0.0:
                    distance_meters = 0
                    duration_seconds = 0
                else:
                    road_m = straight_m * ROAD_DETOUR_FACTOR
                    distance_meters = max(1, round(road_m))
                    duration_seconds = max(1, round(road_m / speed_mps))

            results[dest.destination_id] = RouteEstimate(
                destination_id=dest.destination_id,
                duration_seconds=duration_seconds,
                distance_meters=distance_meters,
                provider=self.provider_name,
                estimated_at=now,
                cached=False,
            )

        return results
