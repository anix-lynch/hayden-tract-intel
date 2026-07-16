# Hayden Tract Career Intelligence

A production-quality ETL pipeline that turns "every real business within
walking/biking distance of an address" into a structured, scored CRM: SQLite
system of record, interactive map, CSV/JSON exports, prioritized walking
routes, and a job-tracker CRM — all rerunnable monthly with zero manual cleanup.

**Case study / demo:** [Hayden Tract](https://en.wikipedia.org/wiki/Hayden_Tract),
Culver City's dense media/tech corridor (Sony Pictures, Apple, TikTok, Scopely,
ChowNow, and dozens of smaller studios/startups packed into under 2 square miles) —
a good stress test for a geo-discovery pipeline because Google's own business
directory is genuinely messy there (shared studio lots, coworking suites,
address components that get miscategorized as businesses). See `examples/demo_output/`
for a live run's full output.

Any address works — this isn't Hayden-Tract-specific code, just a fitting demo location.

## Architecture

```
Google Geocoding API  ──▶ origin lat/lng
Google Places API (New)
  ├─ Nearby Search (business types: corporate_office, coworking_space,
  │   business_center, television_studio)
  └─ Text Search (anchor queries: named companies + generic "tech startup",
      "coworking space", "gaming studio", etc.)
        │  3 radius passes: 0.5mi / 1.0mi / 1.5mi
        ▼
   dedupe by place_id, drop non-business address fragments
        ▼
Google Routes API (Compute Route Matrix) ──▶ real WALK + BICYCLE distance/time
        ▼
enrich.py ──▶ industry classification + 1-5 career-fit score + priority tier
        ▼
SQLite (companies + crm tables)  ──▶  companies.csv / companies.json /
                                       interactive_map.html / walking_route_day_*.md /
                                       crm.csv / STATS.md
```

Data source priority: Google Places (New) → Google Geocoding → OpenStreetMap/Nominatim
fallback (`hayden_tract/sources/osm.py`, wired but only invoked if the Google key is
unavailable — Google covered 100% of results in every run so far).

Typed end to end: Pydantic models, `tenacity` retry/backoff on every HTTP call, a
polite rate limiter on Places calls, SQLite as the single source of truth (upserts
by `place_id`, so reruns only add new/changed businesses), and a Typer CLI —
no notebooks, everything runs from the command line.

## Setup

```bash
git clone <this repo>
cd hayden-tract-intel
uv sync
export GOOGLE_MAPS_API_KEY="..."   # needs Geocoding API, Places API (New), Routes API enabled
```

Copy `config.example.yaml` → `config.yaml` and set the address + radii you want.
**`config.yaml` and `output/` are gitignored** — the pipeline itself never contains
a real address; that only lives in your local, untracked config.

## Run

```bash
uv run hayden discover   # hits Google APIs, dedupes, enriches, writes to SQLite
uv run hayden build      # regenerates all deliverables from SQLite (no API calls)
uv run hayden run-all    # both, in sequence — safe to cron/launchd monthly
```

## Deliverables

| File | What it is |
|---|---|
| `companies.csv` / `companies.json` | Full company dataset |
| `companies.sqlite` | System of record (`companies` + `crm` tables) |
| `interactive_map.html` | Folium map, color-coded by industry, toggleable layers, click for details |
| `walking_route_day_1/2/3.md` | 3-day walking plan, nearest-neighbor ordered, prioritized by career score |
| `crm.csv` | Job tracker seeded from every non-Ignore company |
| `STATS.md` | Category counts, top-20 lists, largest employers |

## Career-Fit Scoring

1-5 raw score → priority tier (Dream ★★★★★ / Great ★★★★ / Good ★★★ / Low ★★ / Ignore ★),
weighted toward Data/Analytics/AI/ML Engineering, Forward Deployed Engineer,
Solutions/Platform Engineer, and DevRel — configurable in `enrich.py` for a
different target role.

- **Curated anchors** (e.g. Sony Pictures, Apple, TikTok, Pinterest, ChowNow, Scopely
  in the demo) are hand-scored — generic Places category tags don't know these
  do heavy ML/data engineering work.
- Everything else is scored from industry classification.
- A branded coworking operator (WeWork, Regus, BLANKSPACES) counts as a real employer.
  An **unbranded** shared suite tagged `coworking_space` (Google also tags wellness
  centers and event venues this way) is left in `Other` at low priority with a note —
  the actual tenant companies aren't resolvable from the Places API and shouldn't be
  guessed at.

## Known limitations (real, not smoothed over)

- The demo run didn't turn up every well-known anchor (e.g. TikTok/Pinterest offices
  can sit just outside a 1.5-mile ring, or list under a name Places doesn't match) —
  bump `radii_miles` in config to widen the net.
- Google Places' business-type coverage skews toward what's searchable/reviewed;
  small private company suites without a public storefront presence get under-counted.
- `career_score` is a heuristic, not ground truth — it's meant to triage outreach
  effort, not predict hiring probability.

## Privacy

Real addresses never enter source or git history — `config.yaml` and `output/`
are gitignored by default. `examples/demo_output/` is the only committed dataset,
generated against a public neighborhood name (Hayden Tract), never a private address.
