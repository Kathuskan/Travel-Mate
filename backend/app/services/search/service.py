from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.enums import FeeStatus, VerificationStatus
from app.repositories.destination_repo import (
    DestinationCandidate,
    DestinationRepository,
    FeeFilterType,
)
from app.schemas.search import SearchRequest, SearchResponse, SearchResultItem
from app.services.recommendations.ranking import (
    build_empty_suggestions,
    build_match_reasons,
    compute_ranking_score,
)
from app.services.routing.base import (
    Coordinate,
    DestinationPoint,
    RouteEstimate,
    RoutingProviderError,
)
from app.services.routing.service import RoutingService


class SearchService:
    """Orchestrates spatial filter -> route matrix -> time filter -> ranking -> pagination."""

    def __init__(
        self,
        *,
        repo: DestinationRepository | None = None,
        routing_service: RoutingService | None = None,
    ) -> None:
        self.repo = repo or DestinationRepository()
        self.routing_service = routing_service or RoutingService()

    def _apply_defense_in_depth_filters(
        self,
        candidates: list[DestinationCandidate],
        request: SearchRequest,
    ) -> list[DestinationCandidate]:
        """Double-check non-negotiable integrity invariants even on mocked repository results."""
        filtered: list[DestinationCandidate] = []
        requested_cats = set(request.categories) if request.categories else None
        keyword = request.keyword.strip().lower() if request.keyword else None

        for candidate in candidates:
            if candidate.verification_status != VerificationStatus.VERIFIED:
                continue
            if candidate.distance_km > request.radius_km:
                continue
            if request.fee_type == FeeFilterType.FREE and candidate.fee_status != FeeStatus.FREE:
                continue
            if request.fee_type == FeeFilterType.PAID and candidate.fee_status != FeeStatus.PAID:
                continue
            if requested_cats and not (set(candidate.categories) & requested_cats):
                continue
            if keyword:
                haystack = f"{candidate.name} {candidate.description or ''}".lower()
                if keyword not in haystack:
                    continue
            filtered.append(candidate)

        return filtered

    def search(
        self,
        session: Session,
        request: SearchRequest,
        *,
        now: datetime | None = None,
    ) -> SearchResponse:
        raw_candidates = self.repo.find_candidates(
            session,
            latitude=request.latitude,
            longitude=request.longitude,
            radius_km=request.radius_km,
            fee_type=request.fee_type,
            categories=request.categories,
            keyword=request.keyword,
        )
        candidates = self._apply_defense_in_depth_filters(raw_candidates, request)

        if not candidates:
            return SearchResponse(
                total=0,
                limit=request.limit,
                offset=request.offset,
                completeness="complete",
                routing_error=None,
                results=[],
                suggestions=build_empty_suggestions(
                    radius_km=request.radius_km,
                    max_travel_minutes=request.max_travel_minutes,
                    fee_type=request.fee_type,
                    categories=request.categories,
                    travel_mode=request.travel_mode,
                ),
            )

        origin = Coordinate(lat=request.latitude, lng=request.longitude)
        dest_points = [
            DestinationPoint(
                destination_id=c.id,
                lat=c.route_latitude,
                lng=c.route_longitude,
            )
            for c in candidates
        ]

        completeness: Literal["complete", "partial", "unavailable"] = "complete"
        routing_error: str | None = None
        estimates: dict[UUID, RouteEstimate] = {}

        try:
            estimates = self.routing_service.estimate_matrix(
                session=session,
                origin=origin,
                destinations=dest_points,
                travel_mode=request.travel_mode,
            )
            if len(estimates) == 0:
                completeness = "unavailable"
                routing_error = "Routing estimates were unavailable for all candidates."
            elif len(estimates) < len(candidates):
                completeness = "partial"
                routing_error = "Routing estimates were unavailable for some candidates."
        except RoutingProviderError as exc:
            completeness = "unavailable"
            routing_error = exc.message
            estimates = {}

        now_utc = now or datetime.now(UTC)
        scored_items: list[tuple[float, float, float, str, SearchResultItem]] = []

        for candidate in candidates:
            estimate = estimates.get(candidate.id)
            travel_minutes: float | None = (
                round(estimate.duration_seconds / 60.0, 1) if estimate is not None else None
            )

            # Strict time filter: NEVER mark an unverified route as an exact match
            if request.max_travel_minutes is not None:
                if travel_minutes is None or travel_minutes > request.max_travel_minutes:
                    continue

            score = compute_ranking_score(
                travel_minutes=travel_minutes,
                max_travel_minutes=request.max_travel_minutes,
                destination_categories=candidate.categories,
                requested_categories=request.categories,
                data_quality_score=candidate.data_quality_score,
                verified_at=candidate.verified_at,
                now=now_utc,
            )
            reasons = build_match_reasons(
                radius_km=request.radius_km,
                distance_km=candidate.distance_km,
                travel_minutes=travel_minutes,
                max_travel_minutes=request.max_travel_minutes,
                travel_mode=request.travel_mode,
                destination_slugs=candidate.categories,
                destination_category_names=candidate.category_names,
                requested_categories=request.categories,
                fee_status=candidate.fee_status,
                fee_amount_lkr=candidate.fee_amount_lkr,
            )

            item = SearchResultItem(
                id=candidate.id,
                name=candidate.name,
                district=candidate.district,
                categories=candidate.categories,
                distance_km=candidate.distance_km,
                travel_minutes=travel_minutes,
                travel_mode=request.travel_mode,
                fee_status=candidate.fee_status,
                fee_amount_lkr=candidate.fee_amount_lkr,
                verification_status=candidate.verification_status,
                verified_at=candidate.verified_at,
                latitude=candidate.latitude,
                longitude=candidate.longitude,
                match_reasons=reasons,
                score=score,
            )
            sort_travel = travel_minutes if travel_minutes is not None else float("inf")
            scored_items.append((-score, sort_travel, candidate.distance_km, candidate.name, item))

        # Sort descending by score, then ascending by travel_minutes, distance_km, name
        scored_items.sort(key=lambda entry: (entry[0], entry[1], entry[2], entry[3]))

        total = len(scored_items)
        page_slice = scored_items[request.offset : request.offset + request.limit]
        page_items = [entry[4] for entry in page_slice]

        suggestions = (
            build_empty_suggestions(
                radius_km=request.radius_km,
                max_travel_minutes=request.max_travel_minutes,
                fee_type=request.fee_type,
                categories=request.categories,
                travel_mode=request.travel_mode,
                routing_unavailable=(completeness == "unavailable"),
            )
            if total == 0
            else None
        )

        return SearchResponse(
            total=total,
            limit=request.limit,
            offset=request.offset,
            completeness=completeness,
            routing_error=routing_error,
            results=page_items,
            suggestions=suggestions,
        )
