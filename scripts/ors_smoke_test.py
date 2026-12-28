#!/usr/bin/env python3
"""Opt-in live OpenRouteService smoke test for Sri Lanka pilot routes.

Usage:
    ORS_API_KEY=<your_key> python3 scripts/ors_smoke_test.py

If ORS_API_KEY is unset or empty, this script exits cleanly with status 0 so
CI and local runs without live API credentials are never blocked.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"


def main() -> int:
    api_key = os.getenv("ORS_API_KEY", "").strip()
    if not api_key:
        print(
            "[SKIP] ORS_API_KEY is not set. Skipping live OpenRouteService smoke test "
            "(no routes fabricated)."
        )
        return 0

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.services.routing.base import (
        Coordinate,
        DestinationPoint,
        RoutingProviderError,
        TravelMode,
    )
    from app.services.routing.ors_provider import OpenRouteServiceProvider

    provider = OpenRouteServiceProvider(api_key=api_key, timeout_seconds=10.0)

    pilot_routes = [
        (
            "Kandy City -> Royal Botanical Gardens, Peradeniya",
            Coordinate(lat=7.2906, lng=80.6337),
            DestinationPoint(destination_id=uuid4(), lat=7.2699, lng=80.5966),
            TravelMode.DRIVING,
        ),
        (
            "Nuwara Eliya Town -> Victoria Park",
            Coordinate(lat=6.9497, lng=80.7891),
            DestinationPoint(destination_id=uuid4(), lat=6.9708, lng=80.7706),
            TravelMode.WALKING,
        ),
        (
            "Galle Dutch Fort -> Unawatuna Beach",
            Coordinate(lat=6.0267, lng=80.2170),
            DestinationPoint(destination_id=uuid4(), lat=6.0100, lng=80.2494),
            TravelMode.CYCLING,
        ),
    ]

    failures = 0
    for label, origin, dest, mode in pilot_routes:
        try:
            estimates = provider.get_matrix(origin, [dest], mode)
            estimate = estimates.get(dest.destination_id)
            if estimate is None:
                print(f"[UNROUTABLE] {label} ({mode.value}): no route returned by ORS.")
                failures += 1
                continue

            duration_min = round(estimate.duration_seconds / 60.0, 1)
            distance_km = round(estimate.distance_meters / 1000.0, 2)
            print(
                f"[OK] {label} ({mode.value}): "
                f"{duration_min} min, {distance_km} km via {estimate.provider}"
            )
        except RoutingProviderError as exc:
            print(f"[ERROR] {label} ({mode.value}): {exc.error_code} - {exc.message}")
            failures += 1

    return 1 if failures > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
