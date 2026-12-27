from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RouteEstimate,
    RoutingProvider,
    RoutingProviderError,
    TravelMode,
)
from app.services.routing.cache import DualLayerRouteCache
from app.services.routing.mock_provider import MockRoutingProvider
from app.services.routing.ors_provider import OpenRouteServiceProvider


def get_routing_provider() -> RoutingProvider:
    if settings.ROUTING_PROVIDER.strip().lower() == "openrouteservice":
        return OpenRouteServiceProvider()
    return MockRoutingProvider()


class RoutingService:
    """Coordinates dual-layer route cache and routing provider matrix calls."""

    def __init__(
        self,
        *,
        provider: RoutingProvider | None = None,
        cache: DualLayerRouteCache | None = None,
    ) -> None:
        self.provider = provider or get_routing_provider()
        self.cache = cache or DualLayerRouteCache()

    def estimate_matrix(
        self,
        session: Session,
        origin: Coordinate,
        destinations: list[DestinationPoint],
        travel_mode: TravelMode,
    ) -> dict[UUID, RouteEstimate]:
        if not destinations:
            return {}

        dest_ids = [dest.destination_id for dest in destinations]
        cached_hits = self.cache.get_many(
            session=session,
            origin=origin,
            destination_ids=dest_ids,
            travel_mode=travel_mode,
            provider=self.provider.provider_name,
        )

        uncached = [dest for dest in destinations if dest.destination_id not in cached_hits]
        if not uncached:
            return cached_hits

        fresh = self.provider.get_matrix(
            origin=origin,
            destinations=uncached,
            travel_mode=travel_mode,
        )
        if fresh:
            self.cache.set_many(
                session=session,
                origin=origin,
                estimates=fresh,
                travel_mode=travel_mode,
                provider=self.provider.provider_name,
            )

        return {**cached_hits, **fresh}

    def estimate_for_destination(
        self,
        session: Session,
        origin: Coordinate,
        destination: DestinationPoint,
        travel_mode: TravelMode,
    ) -> RouteEstimate:
        estimates = self.estimate_matrix(
            session=session,
            origin=origin,
            destinations=[destination],
            travel_mode=travel_mode,
        )
        estimate = estimates.get(destination.destination_id)
        if estimate is None:
            raise RoutingProviderError(
                "No route could be computed for the requested destination.",
                provider=self.provider.provider_name,
                error_code="ROUTING_UNROUTABLE",
                retryable=False,
            )
        return estimate
