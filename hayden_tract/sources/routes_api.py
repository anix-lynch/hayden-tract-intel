"""Google Routes API (v2) Compute Route Matrix: real walking/biking distance+time.

One origin (home) x N destinations per travel mode = N billed elements per mode,
far cheaper than one route call per company. Docs:
https://developers.google.com/maps/documentation/routes/compute_route_matrix
"""
from __future__ import annotations

import logging
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
FIELD_MASK = "originIndex,destinationIndex,distanceMeters,duration,condition"

BATCH_SIZE = 25  # Routes API matrix element cap per request is generous; keep batches small+safe


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=1, max=10))
def _matrix_batch(
    home_lat: float, home_lng: float, dest_batch: list[tuple[float, float]], mode: str, api_key: str
) -> list[dict[str, Any]]:
    body = {
        "origins": [
            {"waypoint": {"location": {"latLng": {"latitude": home_lat, "longitude": home_lng}}}}
        ],
        "destinations": [
            {"waypoint": {"location": {"latLng": {"latitude": lat, "longitude": lng}}}}
            for lat, lng in dest_batch
        ],
        "travelMode": mode,
    }
    resp = requests.post(
        MATRIX_URL,
        json=body,
        headers={
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK,
            "Content-Type": "application/json",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        logger.warning("Route matrix %s (%s): %s", resp.status_code, mode, resp.text[:300])
    resp.raise_for_status()
    return resp.json()


def walk_bike_distances(
    home_lat: float, home_lng: float, destinations: list[tuple[float, float]], api_key: str
) -> dict[str, list[dict[str, float | None]]]:
    """Returns {'WALK': [...], 'BICYCLE': [...]} each aligned to `destinations` order."""
    out: dict[str, list[dict[str, float | None]]] = {"WALK": [], "BICYCLE": []}
    for mode in ("WALK", "BICYCLE"):
        results: list[dict[str, float | None]] = [
            {"distance_mi": None, "time_min": None} for _ in destinations
        ]
        for start in range(0, len(destinations), BATCH_SIZE):
            batch = destinations[start : start + BATCH_SIZE]
            try:
                elements = _matrix_batch(home_lat, home_lng, batch, mode, api_key)
            except Exception:
                logger.exception("Route matrix batch failed for mode=%s start=%s", mode, start)
                continue
            for el in elements:
                if el.get("condition") != "ROUTE_EXISTS":
                    continue
                idx = start + el["destinationIndex"]
                meters = el.get("distanceMeters")
                duration_s = el.get("duration")
                if isinstance(duration_s, str):
                    duration_s = float(duration_s.rstrip("s"))
                results[idx] = {
                    "distance_mi": (meters / 1609.34) if meters is not None else None,
                    "time_min": (duration_s / 60.0) if duration_s is not None else None,
                }
        out[mode] = results
    return out
