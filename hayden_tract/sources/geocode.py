from __future__ import annotations

import logging

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def geocode_address(address: str, api_key: str) -> tuple[float, float]:
    """Resolve a street address to (lat, lng) via Google Geocoding API."""
    resp = requests.get(
        GEOCODE_URL,
        params={"address": address, "key": api_key},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "OK" or not data.get("results"):
        raise RuntimeError(f"Geocoding failed for '{address}': {data.get('status')} {data.get('error_message', '')}")
    loc = data["results"][0]["geometry"]["location"]
    logger.info("Geocoded %s -> (%s, %s)", address, loc["lat"], loc["lng"])
    return loc["lat"], loc["lng"]
