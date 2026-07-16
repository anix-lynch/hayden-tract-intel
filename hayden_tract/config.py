"""Config loading. API keys come from env (never hardcoded)."""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


class HomeLocation(BaseModel):
    address: str
    lat: float | None = None
    lng: float | None = None


class Settings(BaseModel):
    home: HomeLocation
    radii_miles: list[float] = [0.5, 1.0, 1.5]
    google_maps_api_key: str | None = None
    output_dir: Path = PROJECT_ROOT / "output"
    log_dir: Path = PROJECT_ROOT / "logs"
    db_path: Path = PROJECT_ROOT / "output" / "companies.sqlite"
    walking_speed_mph: float = 3.0
    biking_speed_mph: float = 10.0
    requests_per_second: float = 8.0  # Places API New default QPS ceiling is generous; stay polite


def load_settings(config_path: Path | None = None) -> Settings:
    path = config_path or DEFAULT_CONFIG_PATH
    raw: dict = {}
    if path.exists():
        raw = yaml.safe_load(path.read_text()) or {}

    home = raw.get("home", {})
    if not home.get("address"):
        raise RuntimeError(
            "No home address configured. Set `home.address` in config.yaml "
            "(gitignored — never hardcode a real address in source)."
        )

    kwargs: dict = dict(
        home=HomeLocation(**home),
        radii_miles=raw.get("radii_miles", [0.5, 1.0, 1.5]),
        google_maps_api_key=os.environ.get("GOOGLE_MAPS_GODMODE_KEY")
        or os.environ.get("GOOGLE_MAPS_API_KEY")
        or raw.get("google_maps_api_key"),
    )
    if raw.get("output_dir"):
        out_dir = PROJECT_ROOT / raw["output_dir"]
        kwargs["output_dir"] = out_dir
        kwargs["db_path"] = out_dir / "companies.sqlite"
    if raw.get("log_dir"):
        kwargs["log_dir"] = PROJECT_ROOT / raw["log_dir"]

    settings = Settings(**kwargs)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    return settings
