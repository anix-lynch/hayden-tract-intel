# hayden-tract-intel

Geo-discovery ETL: Google Places API (New) + Routes API -> SQLite -> CSV/JSON/map/CRM.

## Setup

```
uv sync
export GOOGLE_MAPS_API_KEY="..."   # Geocoding API, Places API (New), Routes API
cp config.example.yaml config.yaml   # set home.address + radii_miles
```

## Run

```
uv run hayden discover   # Google APIs -> dedupe -> enrich -> SQLite
uv run hayden build      # SQLite -> companies.csv/json, interactive_map.html,
                          # walking_route_day_1/2/3.md, crm.csv, STATS.md
uv run hayden run-all    # both; idempotent (place_id upsert), safe to cron
```

`--config-path <file>` overrides which config to use (see `config.demo.yaml`
for the public demo run in `examples/demo_output/`).

`config.yaml` and `output/` are gitignored.

## Modules

- `hayden_tract/sources/geocode.py` — address -> lat/lng
- `hayden_tract/sources/places_api.py` — Nearby Search + Text Search (New)
- `hayden_tract/sources/routes_api.py` — Compute Route Matrix (walk/bike)
- `hayden_tract/sources/osm.py` — Nominatim fallback (unused unless Google key absent)
- `hayden_tract/enrich.py` — industry classification + 1-5 score -> priority tier
- `hayden_tract/db.py` — SQLite schema/upsert (`companies`, `crm` tables)
- `hayden_tract/map_builder.py` — Folium map
- `hayden_tract/walking_planner.py` — nearest-neighbor day-plan routing
- `hayden_tract/cli.py` — Typer entrypoint (`discover`, `build`, `run-all`)
