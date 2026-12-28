from datetime import UTC, datetime
from decimal import Decimal

from app.models.enums import FeeStatus
from app.repositories.destination_repo import FeeFilterType
from app.services.routing.base import TravelMode

# Guest P0 normalized weights (SPEC.md §3, sum = 1.000)
W_TRAVEL_TIME = 0.367
W_CATEGORY = 0.267
W_QUALITY = 0.211
W_FRESHNESS = 0.155

FRESHNESS_HORIZON_DAYS = 365.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def score_travel_time(
    travel_minutes: float | None,
    max_travel_minutes: float | None,
) -> float:
    """Normalize travel-time suitability to [0, 1] (faster = higher)."""
    if travel_minutes is None:
        return 0.0
    minutes = max(0.0, float(travel_minutes))
    if max_travel_minutes is not None and max_travel_minutes > 0:
        return _clamp01(1.0 - (minutes / float(max_travel_minutes)))
    # Smooth decay when no explicit travel-time ceiling is given
    return _clamp01(1.0 / (1.0 + (minutes / 60.0)))


def score_category_relevance(
    destination_slugs: list[str],
    requested_slugs: list[str] | None,
) -> float:
    """1.0 when matching requested categories, neutral 0.5 when no category filter given."""
    if not requested_slugs:
        return 0.5
    if set(destination_slugs) & set(requested_slugs):
        return 1.0
    return 0.0


def score_data_quality(data_quality_score: float) -> float:
    return _clamp01(float(data_quality_score))


def score_freshness(
    verified_at: datetime | None,
    *,
    now: datetime | None = None,
) -> float:
    """Recent human verification scores higher; None scores 0.0."""
    if verified_at is None:
        return 0.0
    now_utc = (now or datetime.now(UTC)).astimezone(UTC)
    ver_utc = (
        verified_at.replace(tzinfo=UTC)
        if verified_at.tzinfo is None
        else verified_at.astimezone(UTC)
    )
    age_days = max(0.0, (now_utc - ver_utc).total_seconds() / 86400.0)
    return _clamp01(1.0 - (age_days / FRESHNESS_HORIZON_DAYS))


def compute_ranking_score(
    *,
    travel_minutes: float | None,
    max_travel_minutes: float | None,
    destination_categories: list[str],
    requested_categories: list[str] | None,
    data_quality_score: float,
    verified_at: datetime | None,
    now: datetime | None = None,
) -> float:
    """Rule-based Guest P0 ranking formula: S = 0.367*T + 0.267*C + 0.211*Q + 0.155*F."""
    t_score = score_travel_time(travel_minutes, max_travel_minutes)
    c_score = score_category_relevance(destination_categories, requested_categories)
    q_score = score_data_quality(data_quality_score)
    f_score = score_freshness(verified_at, now=now)

    total = (
        W_TRAVEL_TIME * t_score
        + W_CATEGORY * c_score
        + W_QUALITY * q_score
        + W_FRESHNESS * f_score
    )
    return round(total, 4)


def build_match_reasons(
    *,
    radius_km: float,
    distance_km: float,
    travel_minutes: float | None,
    max_travel_minutes: float | None,
    travel_mode: TravelMode,
    destination_slugs: list[str],
    destination_category_names: list[str],
    requested_categories: list[str] | None,
    fee_status: FeeStatus,
    fee_amount_lkr: Decimal | None,
) -> list[str]:
    """Build factual match_reasons derived strictly from verified fields and computed routes."""
    reasons: list[str] = [
        f"Within your {radius_km:g} km radius ({distance_km:.1f} km away)",
    ]

    if travel_minutes is not None:
        rounded_min = round(travel_minutes)
        if max_travel_minutes is not None:
            reasons.append(
                f"Estimated {rounded_min} min by {travel_mode.value} "
                f"(within {max_travel_minutes:g} min limit)"
            )
        else:
            reasons.append(f"Estimated {rounded_min} min by {travel_mode.value}")

    if requested_categories:
        req_set = set(requested_categories)
        slug_to_name = dict(zip(destination_slugs, destination_category_names, strict=False))
        matched_names = [
            slug_to_name.get(slug, slug)
            for slug in destination_slugs
            if slug in req_set
        ]
        if matched_names:
            reasons.append(f"Matches {', '.join(matched_names)}")

    if fee_status == FeeStatus.FREE:
        reasons.append("Free entrance")
    elif fee_status == FeeStatus.PAID:
        if fee_amount_lkr is not None:
            reasons.append(f"Paid entrance (LKR {fee_amount_lkr:,.0f})")
        else:
            reasons.append("Paid entrance")

    return reasons


def build_empty_suggestions(
    *,
    radius_km: float,
    max_travel_minutes: float | None,
    fee_type: FeeFilterType,
    categories: list[str] | None,
    travel_mode: TravelMode,
    routing_unavailable: bool = False,
) -> list[str]:
    """Return non-silent, actionable suggestions when no exact matches are found."""
    suggestions: list[str] = []

    if routing_unavailable:
        suggestions.append(
            "Routing estimates are temporarily unavailable; try again shortly or remove the "
            "maximum travel-time filter."
        )
    if radius_km < 100.0:
        suggestions.append(f"Try increasing your search radius beyond {radius_km:g} km.")
    if max_travel_minutes is not None:
        suggestions.append(
            f"Try increasing your max travel time beyond {max_travel_minutes:g} minutes."
        )
    if fee_type == FeeFilterType.FREE:
        suggestions.append(
            "Try setting fee filter to 'both' to include paid and unconfirmed-fee destinations."
        )
    elif fee_type == FeeFilterType.PAID:
        suggestions.append("Try setting fee filter to 'both' to also include free destinations.")
    if categories:
        suggestions.append("Try broadening or clearing your category filter.")
    if travel_mode in (TravelMode.WALKING, TravelMode.CYCLING):
        suggestions.append("Try switching travel mode to 'driving' for wider reach.")

    return suggestions
