from __future__ import annotations

import json
import logging
from pathlib import Path

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.progress import track

from hayden_tract import db
from hayden_tract.config import load_settings
from hayden_tract.crm import write_crm_csv
from hayden_tract.enrich import enrich_company, is_real_business
from hayden_tract.geo import haversine_miles
from hayden_tract.map_builder import build_map
from hayden_tract.models import Company
from hayden_tract.sources.geocode import geocode_address
from hayden_tract.sources.places_api import COMPANY_SIGNAL_TYPES, nearby_search, text_search_all_pages
from hayden_tract.sources.routes_api import walk_bike_distances
from hayden_tract.stats import generate_stats_markdown
from hayden_tract.walking_planner import build_day_plans, write_day_markdown

app = typer.Typer(help="Hayden Tract Career Intelligence — discover every employer within walking/biking distance.")
console = Console()

# Known anchors from the brief + generic categories, run as Text Search queries so we
# catch companies whose Places listing isn't tagged corporate_office/coworking_space.
ANCHOR_QUERIES = [
    "Sony Pictures Studios",
    "Hayden Tract office",
    "Apple Culver City office",
    "TikTok office Culver City",
    "Pinterest office Culver City",
    "ChowNow office",
    "Scopely office",
    "tech startup office Culver City",
    "software company Culver City",
    "coworking space Culver City",
    "media company Culver City",
    "gaming studio Culver City",
]


def _setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[
            RichHandler(console=console, show_path=False),
            logging.FileHandler(log_dir / "pipeline.log"),
        ],
    )


@app.command()
def discover(config_path: Path = typer.Option(None, help="Path to config.yaml")) -> None:
    """Run Nearby + Text Search across all 3 radius passes, dedupe, enrich, score, and persist."""
    settings = load_settings(config_path)
    _setup_logging(settings.log_dir)
    log = logging.getLogger("discover")

    if not settings.google_maps_api_key:
        console.print("[red]No Google Maps API key found (GOOGLE_MAPS_GODMODE_KEY / GOOGLE_MAPS_API_KEY).[/red]")
        raise typer.Exit(1)

    home = settings.home
    if home.lat is None or home.lng is None:
        home.lat, home.lng = geocode_address(home.address, settings.google_maps_api_key)
        log.info("Home resolved to (%s, %s)", home.lat, home.lng)

    found: dict[str, Company] = {}

    for radius_mi in track(settings.radii_miles, description="Radius passes"):
        radius_m = radius_mi * 1609.34
        log.info("=== Radius pass: %s mi (%.0f m) ===", radius_mi, radius_m)

        raw_places = nearby_search(
            home.lat, home.lng, radius_m, settings.google_maps_api_key, included_types=COMPANY_SIGNAL_TYPES
        )
        log.info("Nearby Search (business types): %d raw results", len(raw_places))

        for query in ANCHOR_QUERIES:
            raw_places += text_search_all_pages(query, home.lat, home.lng, radius_m, settings.google_maps_api_key)

        log.info("Total raw (pre-dedupe) after text search: %d", len(raw_places))

        for p in raw_places:
            place_id = p.get("id")
            if not place_id:
                continue
            loc = p.get("location", {})
            lat, lng = loc.get("latitude"), loc.get("longitude")
            if lat is None or lng is None:
                continue

            straight_line = haversine_miles(home.lat, home.lng, lat, lng)
            if straight_line > max(settings.radii_miles) * 1.15:
                # Text search location-bias is soft; drop obvious outliers beyond our widest ring.
                continue

            if place_id in found:
                found[place_id].radius_pass_mi = min(found[place_id].radius_pass_mi or radius_mi, radius_mi)
                continue

            company = Company(
                place_id=place_id,
                name=p.get("displayName", {}).get("text", "Unknown"),
                address=p.get("formattedAddress", ""),
                lat=lat,
                lng=lng,
                website=p.get("websiteUri"),
                phone=p.get("nationalPhoneNumber") or p.get("internationalPhoneNumber"),
                google_types=p.get("types", []),
                rating=p.get("rating"),
                user_ratings_total=p.get("userRatingCount"),
                business_status=p.get("businessStatus"),
                straight_line_distance_mi=straight_line,
                radius_pass_mi=radius_mi,
            )
            if not is_real_business(company):
                continue
            found[place_id] = company

    companies = list(found.values())
    log.info("Deduplicated total: %d unique companies", len(companies))

    if companies:
        destinations = [(c.lat, c.lng) for c in companies]
        log.info("Fetching real walk/bike distances via Routes API for %d companies...", len(destinations))
        distances = walk_bike_distances(home.lat, home.lng, destinations, settings.google_maps_api_key)
        for i, c in enumerate(companies):
            walk = distances["WALK"][i]
            bike = distances["BICYCLE"][i]
            c.walking_distance_mi = walk["distance_mi"]
            c.walking_time_min = walk["time_min"]
            c.biking_distance_mi = bike["distance_mi"]
            c.biking_time_min = bike["time_min"]

    for c in companies:
        enrich_company(c)

    conn = db.connect(settings.db_path)
    db.upsert_companies(conn, companies)
    inserted = db.seed_crm(conn)
    conn.close()

    console.print(f"[green]Discovered {len(companies)} companies. CRM seeded with {inserted} new rows.[/green]")
    console.print(f"[green]SQLite DB: {settings.db_path}[/green]")


@app.command()
def build(config_path: Path = typer.Option(None, help="Path to config.yaml")) -> None:
    """Generate companies.csv/json, interactive_map.html, walking routes, crm.csv, and stats."""
    settings = load_settings(config_path)
    _setup_logging(settings.log_dir)

    home = settings.home
    if home.lat is None or home.lng is None:
        home.lat, home.lng = geocode_address(home.address, settings.google_maps_api_key)

    conn = db.connect(settings.db_path)
    companies = db.fetch_all_companies(conn)
    crm_rows = db.fetch_crm(conn)
    conn.close()

    if not companies:
        console.print("[yellow]No companies in DB yet. Run `hayden discover` first.[/yellow]")
        raise typer.Exit(1)

    import pandas as pd

    df = pd.DataFrame(companies)
    df.to_csv(settings.output_dir / "companies.csv", index=False)
    (settings.output_dir / "companies.json").write_text(json.dumps(companies, indent=2, default=str))
    console.print(f"[green]Wrote companies.csv + companies.json ({len(companies)} rows)[/green]")

    build_map(companies, home.lat, home.lng, settings.output_dir / "interactive_map.html", home_label="Home")
    console.print("[green]Wrote interactive_map.html[/green]")

    write_crm_csv(crm_rows, settings.output_dir / "crm.csv")
    console.print(f"[green]Wrote crm.csv ({len(crm_rows)} rows)[/green]")

    day_plans = build_day_plans(companies, home.lat, home.lng, num_days=3)
    for i, plan in enumerate(day_plans, 1):
        write_day_markdown(i, plan, settings.output_dir / f"walking_route_day_{i}.md", home_label="Home")
    console.print(f"[green]Wrote walking_route_day_1/2/3.md[/green]")

    generate_stats_markdown(companies, settings.output_dir / "STATS.md")
    console.print("[green]Wrote STATS.md[/green]")


@app.command()
def run_all(config_path: Path = typer.Option(None, help="Path to config.yaml")) -> None:
    """Full pipeline: discover -> build. Safe to rerun monthly (dedupes + upserts)."""
    discover(config_path)
    build(config_path)


if __name__ == "__main__":
    app()
