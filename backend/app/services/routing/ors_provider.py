from datetime import UTC, datetime
from uuid import UUID

import httpx

from app.core.config import settings
from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RouteEstimate,
    RoutingProvider,
    RoutingProviderError,
    TravelMode,
)

ORS_PROFILE_MAP: dict[TravelMode, str] = {
    TravelMode.WALKING: "foot-walking",
    TravelMode.DRIVING: "driving-car",
    TravelMode.CYCLING: "cycling-regular",
}


class OpenRouteServiceProvider(RoutingProvider):
    """OpenRouteService Matrix API provider with strict timeout and error handling."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = settings.ORS_API_KEY if api_key is None else api_key
        self._base_url = (base_url or settings.ORS_BASE_URL).rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "openrouteservice"

    def get_matrix(
        self,
        origin: Coordinate,
        destinations: list[DestinationPoint],
        travel_mode: TravelMode,
    ) -> dict[UUID, RouteEstimate]:
        if not destinations:
            return {}

        if not self._api_key or not self._api_key.strip():
            raise RoutingProviderError(
                "OpenRouteService API key is not configured.",
                provider=self.provider_name,
                error_code="ROUTING_AUTH_ERROR",
                retryable=False,
            )

        profile = ORS_PROFILE_MAP[travel_mode]
        url = f"{self._base_url}/v2/matrix/{profile}"

        # ORS expects [longitude, latitude] coordinate pairs
        locations = [[origin.lng, origin.lat]] + [[d.lng, d.lat] for d in destinations]
        payload = {
            "locations": locations,
            "sources": [0],
            "destinations": list(range(1, len(locations))),
            "metrics": ["duration", "distance"],
        }
        headers = {
            "Authorization": self._api_key,
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise RoutingProviderError(
                "OpenRouteService request timed out.",
                provider=self.provider_name,
                error_code="ROUTING_TIMEOUT",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise RoutingProviderError(
                f"OpenRouteService network error: {exc}",
                provider=self.provider_name,
                error_code="ROUTING_PROVIDER_UNAVAILABLE",
                retryable=True,
            ) from exc

        if response.status_code in (401, 403):
            # Never retry on invalid credentials
            raise RoutingProviderError(
                "OpenRouteService rejected the API key.",
                provider=self.provider_name,
                error_code="ROUTING_AUTH_ERROR",
                status_code=response.status_code,
                retryable=False,
            )

        if response.status_code >= 400:
            raise RoutingProviderError(
                f"OpenRouteService returned HTTP {response.status_code}.",
                provider=self.provider_name,
                error_code="ROUTING_PROVIDER_UNAVAILABLE",
                status_code=response.status_code,
                retryable=response.status_code >= 500 or response.status_code == 429,
            )

        try:
            data = response.json()
            durations_row = data["durations"][0]
            distances_row = data["distances"][0]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise RoutingProviderError(
                "Malformed matrix response from OpenRouteService.",
                provider=self.provider_name,
                error_code="ROUTING_INVALID_RESPONSE",
                retryable=False,
            ) from exc

        if len(durations_row) != len(destinations) or len(distances_row) != len(destinations):
            raise RoutingProviderError(
                "OpenRouteService matrix response length mismatch.",
                provider=self.provider_name,
                error_code="ROUTING_INVALID_RESPONSE",
                retryable=False,
            )

        now = datetime.now(UTC)
        results: dict[UUID, RouteEstimate] = {}
        for idx, dest in enumerate(destinations):
            raw_dur = durations_row[idx]
            raw_dist = distances_row[idx]
            if raw_dur is None or raw_dist is None:
                # Never fabricate a duration for unroutable destinations
                continue
            results[dest.destination_id] = RouteEstimate(
                destination_id=dest.destination_id,
                duration_seconds=round(float(raw_dur)),
                distance_meters=round(float(raw_dist)),
                provider=self.provider_name,
                estimated_at=now,
                cached=False,
            )

        return results
