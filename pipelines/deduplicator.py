import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

EARTH_RADIUS_METERS = 6_371_000.0


@dataclass(frozen=True)
class DuplicateFlag:
    index_a: int
    index_b: int
    name_a: str
    name_b: str
    distance_meters: float
    name_similarity: float
    reason: str


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 points."""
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


def normalize_name_for_match(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", name.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def name_similarity(name_a: str, name_b: str) -> float:
    norm_a = normalize_name_for_match(name_a)
    norm_b = normalize_name_for_match(name_b)
    if not norm_a or not norm_b:
        return 0.0
    return SequenceMatcher(None, norm_a, norm_b).ratio()


def find_potential_duplicates(
    records: list[dict[str, Any]],
    max_distance_meters: float = 250.0,
    min_name_similarity: float = 0.78,
) -> list[DuplicateFlag]:
    """Flag potential duplicate records by proximity + normalized name similarity.

    Never auto-merges or drops ambiguous records; returns flags for human review.
    """
    flags: list[DuplicateFlag] = []
    count = len(records)

    for i in range(count):
        rec_a = records[i]
        for j in range(i + 1, count):
            rec_b = records[j]
            dist = haversine_meters(
                float(rec_a["lat"]),
                float(rec_a["lng"]),
                float(rec_b["lat"]),
                float(rec_b["lng"]),
            )
            if dist > max_distance_meters:
                continue

            sim = name_similarity(str(rec_a["name"]), str(rec_b["name"]))
            if sim >= min_name_similarity:
                flags.append(
                    DuplicateFlag(
                        index_a=i,
                        index_b=j,
                        name_a=str(rec_a["name"]),
                        name_b=str(rec_b["name"]),
                        distance_meters=round(dist, 2),
                        name_similarity=round(sim, 4),
                        reason=(
                            f"Potential duplicate: {round(dist, 1)}m apart with "
                            f"name similarity {round(sim, 2)}"
                        ),
                    )
                )

    return flags
