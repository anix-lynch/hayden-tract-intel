"""Google Places API (New) client: Nearby Search + Text Search.

Docs: https://developers.google.com/maps/documentation/places/web-service/nearby-search
      https://developers.google.com/maps/documentation/places/web-service/text-search
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

NEARBY_URL = "https://places.googleapis.com/v1/places:searchNearby"
TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

FIELD_MASK = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.websiteUri",
        "places.nationalPhoneNumber",
        "places.internationalPhoneNumber",
        "places.types",
        "places.primaryType",
        "places.rating",
        "places.userRatingCount",
        "places.businessStatus",
    ]
)

# Business-category types (Table A) that signal an actual company/office rather than
# a restaurant, gym, retail store, etc. Confirmed against Google's place-type reference.
COMPANY_SIGNAL_TYPES = [
    "corporate_office",
    "coworking_space",
    "business_center",
    "television_studio",
]

MIN_REQUEST_INTERVAL_S = 0.15  # polite pacing, ~6-7 req/s


class RateLimiter:
    def __init__(self, interval_s: float = MIN_REQUEST_INTERVAL_S) -> None:
        self.interval_s = interval_s
        self._last = 0.0

    def wait(self) -> None:
        elapsed = time.monotonic() - self._last
        if elapsed < self.interval_s:
            time.sleep(self.interval_s - elapsed)
        self._last = time.monotonic()


_limiter = RateLimiter()


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=1, max=10))
def nearby_search(
    lat: float,
    lng: float,
    radius_m: float,
    api_key: str,
    included_types: list[str] | None = None,
    max_result_count: int = 20,
) -> list[dict[str, Any]]:
    """Nearby Search (New). Max 20 results per call (no pagination in this endpoint)."""
    _limiter.wait()
    body: dict[str, Any] = {
        "maxResultCount": max_result_count,
        "locationRestriction": {
            "circle": {"center": {"latitude": lat, "longitude": lng}, "radius": radius_m}
        },
    }
    if included_types:
        body["includedTypes"] = included_types

    resp = requests.post(
        NEARBY_URL,
        json=body,
        headers={
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK,
            "Content-Type": "application/json",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        logger.warning("Nearby search %s: %s", resp.status_code, resp.text[:300])
    resp.raise_for_status()
    return resp.json().get("places", [])


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=1, max=10))
def text_search(
    query: str,
    lat: float,
    lng: float,
    radius_m: float,
    api_key: str,
    page_token: str | None = None,
) -> dict[str, Any]:
    """Text Search (New). Supports pagination via nextPageToken (up to 3 pages / 60 results)."""
    _limiter.wait()
    body: dict[str, Any] = {
        "textQuery": query,
        "locationBias": {
            "circle": {"center": {"latitude": lat, "longitude": lng}, "radius": radius_m}
        },
    }
    if page_token:
        body["pageToken"] = page_token

    resp = requests.post(
        TEXT_SEARCH_URL,
        json=body,
        headers={
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK + ",nextPageToken",
            "Content-Type": "application/json",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        logger.warning("Text search %s: %s", resp.status_code, resp.text[:300])
    resp.raise_for_status()
    return resp.json()


def text_search_all_pages(
    query: str, lat: float, lng: float, radius_m: float, api_key: str, max_pages: int = 3
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    token: str | None = None
    for page in range(max_pages):
        if page > 0:
            # Google requires a short delay before a pageToken becomes valid.
            time.sleep(2.0)
        data = text_search(query, lat, lng, radius_m, api_key, page_token=token)
        results.extend(data.get("places", []))
        token = data.get("nextPageToken")
        if not token:
            break
    return results
