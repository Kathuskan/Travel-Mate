from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class TravelMode(StrEnum):
    WALKING = "walking"
    DRIVING = "driving"
    CYCLING = "cycling"


@dataclass(frozen=True)
class Coordinate:
    lat: float
    lng: float


@dataclass(frozen=True)
class DestinationPoint:
    destination_id: UUID
    lat: float
    lng: float


@dataclass(frozen=True)
class RouteEstimate:
    destination_id: UUID
    duration_seconds: int
    distance_meters: int
    provider: str
    estimated_at: datetime
    cached: bool = False


class RoutingProviderError(Exception):
    """Raised when a routing provider fails, times out, or cannot compute a route."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        error_code: str = "ROUTING_PROVIDER_UNAVAILABLE",
        status_code: int | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.error_code = error_code
        self.status_code = status_code
        self.retryable = retryable


class RoutingProvider(ABC):
    """Abstract interface for travel-time and route-distance providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Stable identifier for this routing provider."""

    @abstractmethod
    def get_matrix(
        self,
        origin: Coordinate,
        destinations: list[DestinationPoint],
        travel_mode: TravelMode,
    ) -> dict[UUID, RouteEstimate]:
        """Compute route estimates from origin to each destination.

        Implementations must NEVER fabricate durations on provider failure;
        raise RoutingProviderError instead.
        """
