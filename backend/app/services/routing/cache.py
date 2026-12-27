import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.operations import RouteCache
from app.services.routing.base import Coordinate, RouteEstimate, TravelMode

logger = logging.getLogger(__name__)

DEFAULT_CACHE_TTL_SECONDS = 3600
DEFAULT_DATA_VERSION = "v1"


def format_origin_cell_3dp(origin: Coordinate) -> str:
    """Round origin coordinates to 3 decimal places (~110m grid cell)."""
    return f"{origin.lat:.3f},{origin.lng:.3f}"


def build_route_cache_key(
    origin: Coordinate,
    destination_id: UUID,
    travel_mode: TravelMode,
    provider: str,
    data_ver: str = DEFAULT_DATA_VERSION,
) -> str:
    origin_cell = format_origin_cell_3dp(origin)
    return f"{origin_cell}:{destination_id}:{travel_mode.value}:{provider}:{data_ver}"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class DualLayerRouteCache:
    """Two-tier route cache: Redis hot cache with PostgreSQL route_cache fallback."""

    def __init__(
        self,
        *,
        redis_client: Any | None = None,
        ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        data_ver: str = DEFAULT_DATA_VERSION,
    ) -> None:
        self._redis = redis_client
        self._redis_initialized = redis_client is not None
        self.ttl_seconds = ttl_seconds
        self.data_ver = data_ver

    def _get_redis(self) -> Any | None:
        if self._redis_initialized:
            return self._redis
        self._redis_initialized = True
        try:
            self._redis = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
        except Exception:
            logger.warning("Redis client initialization failed; falling back to PostgreSQL cache.")
            self._redis = None
        return self._redis

    def _serialize_estimate(self, estimate: RouteEstimate) -> str:
        return json.dumps(
            {
                "destination_id": str(estimate.destination_id),
                "duration_seconds": estimate.duration_seconds,
                "distance_meters": estimate.distance_meters,
                "provider": estimate.provider,
                "estimated_at": _ensure_utc(estimate.estimated_at).isoformat(),
            }
        )

    def _deserialize_estimate(self, raw: str | bytes) -> RouteEstimate | None:
        try:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            payload = json.loads(text)
            return RouteEstimate(
                destination_id=UUID(payload["destination_id"]),
                duration_seconds=int(payload["duration_seconds"]),
                distance_meters=int(payload["distance_meters"]),
                provider=str(payload["provider"]),
                estimated_at=_ensure_utc(datetime.fromisoformat(payload["estimated_at"])),
                cached=True,
            )
        except (ValueError, KeyError, TypeError):
            return None

    def _redis_get(self, key: str) -> str | bytes | None:
        client = self._get_redis()
        if client is None:
            return None
        try:
            return client.get(key)
        except Exception:
            logger.warning("Redis GET failed for key %s; falling back to PostgreSQL.", key)
            return None

    def _redis_setex(self, key: str, ttl_seconds: int, value: str) -> None:
        client = self._get_redis()
        if client is None or ttl_seconds <= 0:
            return
        try:
            client.setex(key, ttl_seconds, value)
        except Exception:
            logger.warning("Redis SETEX failed for key %s; continuing with PostgreSQL only.", key)

    def get_many(
        self,
        session: Session,
        origin: Coordinate,
        destination_ids: list[UUID],
        travel_mode: TravelMode,
        provider: str,
        *,
        now: datetime | None = None,
    ) -> dict[UUID, RouteEstimate]:
        if not destination_ids:
            return {}

        current_time = _ensure_utc(now or datetime.now(UTC))
        hits: dict[UUID, RouteEstimate] = {}
        missing_by_key: dict[str, UUID] = {}

        # Layer 1: Redis hot cache
        for dest_id in destination_ids:
            cache_key = build_route_cache_key(
                origin=origin,
                destination_id=dest_id,
                travel_mode=travel_mode,
                provider=provider,
                data_ver=self.data_ver,
            )
            raw_cached = self._redis_get(cache_key)
            if raw_cached is not None:
                parsed = self._deserialize_estimate(raw_cached)
                if parsed is not None:
                    hits[dest_id] = parsed
                    continue
            missing_by_key[cache_key] = dest_id

        if not missing_by_key:
            return hits

        # Layer 2: PostgreSQL route_cache fallback
        stmt = select(RouteCache).where(
            RouteCache.cache_key.in_(list(missing_by_key.keys())),
            RouteCache.expires_at > current_time,
        )
        rows = session.scalars(stmt).all()

        for row in rows:
            expires_at = _ensure_utc(row.expires_at)
            if expires_at <= current_time:
                continue

            dest_id = missing_by_key.get(row.cache_key, row.destination_id)
            estimate = RouteEstimate(
                destination_id=dest_id,
                duration_seconds=row.duration_seconds,
                distance_meters=row.distance_meters,
                provider=row.provider,
                estimated_at=current_time,
                cached=True,
            )
            hits[dest_id] = estimate

            remaining_ttl = int((expires_at - current_time).total_seconds())
            if remaining_ttl > 0:
                self._redis_setex(
                    row.cache_key,
                    remaining_ttl,
                    self._serialize_estimate(estimate),
                )

        return hits

    def set_many(
        self,
        session: Session,
        origin: Coordinate,
        estimates: dict[UUID, RouteEstimate],
        travel_mode: TravelMode,
        provider: str,
        *,
        now: datetime | None = None,
    ) -> None:
        if not estimates:
            return

        current_time = _ensure_utc(now or datetime.now(UTC))
        expires_at = current_time + timedelta(seconds=self.ttl_seconds)

        for dest_id, estimate in estimates.items():
            cache_key = build_route_cache_key(
                origin=origin,
                destination_id=dest_id,
                travel_mode=travel_mode,
                provider=provider,
                data_ver=self.data_ver,
            )
            self._redis_setex(
                cache_key,
                self.ttl_seconds,
                self._serialize_estimate(estimate),
            )
            session.merge(
                RouteCache(
                    cache_key=cache_key,
                    destination_id=dest_id,
                    travel_mode=travel_mode.value,
                    provider=provider,
                    duration_seconds=estimate.duration_seconds,
                    distance_meters=estimate.distance_meters,
                    expires_at=expires_at,
                )
            )

        session.commit()
