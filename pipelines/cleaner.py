import copy
import re
from decimal import Decimal, InvalidOperation
from typing import Any

VALID_CATEGORY_SLUGS: frozenset[str] = frozenset(
    {
        "nature-waterfalls",
        "beaches",
        "historical-cultural",
        "religious-sites",
        "parks-recreation",
        "adventure",
        "restaurants-cafes",
        "museums-galleries",
    }
)

CATEGORY_ALIASES: dict[str, str] = {
    "nature": "nature-waterfalls",
    "waterfalls": "nature-waterfalls",
    "nature-and-waterfalls": "nature-waterfalls",
    "beach": "beaches",
    "historical": "historical-cultural",
    "cultural": "historical-cultural",
    "historical-and-cultural": "historical-cultural",
    "religious": "religious-sites",
    "temple": "religious-sites",
    "parks": "parks-recreation",
    "park": "parks-recreation",
    "parks-and-recreation": "parks-recreation",
    "restaurants": "restaurants-cafes",
    "cafes": "restaurants-cafes",
    "cafe": "restaurants-cafes",
    "restaurants-and-cafes": "restaurants-cafes",
    "museums": "museums-galleries",
    "museum": "museums-galleries",
    "galleries": "museums-galleries",
    "museums-and-galleries": "museums-galleries",
}

_VALID_FEE_STATUSES = frozenset({"free", "paid", "unknown"})


def normalize_whitespace(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def normalize_category_slug(raw_slug: str) -> str:
    slug = raw_slug.strip().lower()
    slug = slug.replace("&", " ")
    slug = re.sub(r"[_\s]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return CATEGORY_ALIASES.get(slug, slug)


def _parse_fee_amount(raw_amount: Any) -> Decimal | Any:
    if raw_amount is None or raw_amount == "":
        return None
    if isinstance(raw_amount, bool):
        return raw_amount
    try:
        return Decimal(str(raw_amount).strip())
    except (InvalidOperation, ValueError):
        return raw_amount


def normalize_fee_fields(
    raw_fee_status: Any,
    raw_fee_amount: Any,
) -> tuple[str, Decimal | Any]:
    """Normalize fee_status and fee_amount_lkr while preserving Honest Unknowns.

    Unknown or missing fee_status strictly stays 'unknown' and never becomes 'free'
    or fee_amount_lkr = 0.
    """
    status_str = normalize_whitespace(raw_fee_status)
    fee_status = status_str.lower() if status_str else "unknown"
    if fee_status not in _VALID_FEE_STATUSES:
        fee_status = "unknown"

    fee_amount = _parse_fee_amount(raw_fee_amount)
    if fee_status == "unknown" and fee_amount is None:
        return "unknown", None

    return fee_status, fee_amount


def _normalize_facilities(raw_facilities: Any) -> list[str] | None:
    if raw_facilities is None:
        return None
    if not isinstance(raw_facilities, list):
        return None
    normalized: list[str] = []
    seen: set[str] = set()
    for item in raw_facilities:
        cleaned = normalize_whitespace(item)
        if cleaned:
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                normalized.append(key)
    return normalized or None


def clean_record(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw destination record while preserving raw_payload and Honest Unknowns."""
    raw_payload = copy.deepcopy(raw)

    raw_categories = raw.get("categories") or []
    categories: list[str] = []
    seen_cats: set[str] = set()
    if isinstance(raw_categories, list):
        for cat in raw_categories:
            if isinstance(cat, str) and cat.strip():
                slug = normalize_category_slug(cat)
                if slug not in seen_cats:
                    seen_cats.add(slug)
                    categories.append(slug)

    fee_status, fee_amount_lkr = normalize_fee_fields(
        raw.get("fee_status"),
        raw.get("fee_amount_lkr"),
    )

    return {
        "name": normalize_whitespace(raw.get("name")),
        "district": normalize_whitespace(raw.get("district")),
        "description": normalize_whitespace(raw.get("description")),
        "lat": raw.get("lat"),
        "lng": raw.get("lng"),
        "entrance_lat": raw.get("entrance_lat"),
        "entrance_lng": raw.get("entrance_lng"),
        "categories": categories,
        "fee_status": fee_status,
        "fee_amount_lkr": fee_amount_lkr,
        "opening_hours": raw.get("opening_hours"),
        "facilities": _normalize_facilities(raw.get("facilities")),
        "accessibility": raw.get("accessibility"),
        "seasonal_info": normalize_whitespace(raw.get("seasonal_info")),
        "contact_info": normalize_whitespace(raw.get("contact_info")),
        "verification_status": "pending",
        "verified_at": None,
        "source_name": normalize_whitespace(raw.get("source_name")),
        "source_url": normalize_whitespace(raw.get("source_url")),
        "license": normalize_whitespace(raw.get("license")),
        "raw_payload": raw_payload,
    }


def clean_records(raw_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [clean_record(record) for record in raw_records]
