"""OpenStreetMap / Nominatim fallback — used only if Google Places yields no key or fails.
Nominatim usage policy: max 1 req/sec, must set a real User-Agent.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "hayden-tract-career-intel/0.1 (personal job-search tool)"


def search_nearby(lat: float, lng: float, query: str, radius_deg: float = 0.02) -> list[dict[str, Any]]:
    time.sleep(1.0)  # respect Nominatim's 1 req/s policy
    viewbox = f"{lng - radius_deg},{lat + radius_deg},{lng + radius_deg},{lat - radius_deg}"
    resp = requests.get(
        NOMINATIM_URL,
        params={
            "q": query,
            "format": "jsonv2",
            "viewbox": viewbox,
            "bounded": 1,
            "limit": 20,
        },
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()
