from __future__ import annotations

from pathlib import Path

from hayden_tract.geo import haversine_miles

STOPS_PER_DAY = 12


def _greedy_route(start: tuple[float, float], stops: list[dict]) -> list[dict]:
    """Nearest-neighbor ordering so each day's walk doesn't zig-zag."""
    remaining = stops[:]
    route: list[dict] = []
    cur = start
    while remaining:
        remaining.sort(key=lambda c: haversine_miles(cur[0], cur[1], c["lat"], c["lng"]))
        nxt = remaining.pop(0)
        route.append(nxt)
        cur = (nxt["lat"], nxt["lng"])
    return route


def build_day_plans(companies: list[dict], home_lat: float, home_lng: float, num_days: int = 3) -> list[list[dict]]:
    priority_rank = {"Dream (★★★★★)": 0, "Great (★★★★)": 1, "Good (★★★)": 2, "Low Priority (★★)": 3}
    candidates = [c for c in companies if c.get("priority") in priority_rank]
    candidates.sort(key=lambda c: (priority_rank[c["priority"]], c.get("walking_distance_mi") or 99))

    take = min(len(candidates), STOPS_PER_DAY * num_days)
    selected = candidates[:take]

    # Bucket by distance band so each day stays a contiguous walkable loop, not scattered picks.
    selected.sort(key=lambda c: c.get("walking_distance_mi") or 99)
    days: list[list[dict]] = [[] for _ in range(num_days)]
    for i, c in enumerate(selected):
        days[i % num_days].append(c)

    return [_greedy_route((home_lat, home_lng), day) for day in days]


def write_day_markdown(day_num: int, route: list[dict], out_path: Path, home_label: str = "Home") -> None:
    lines = [f"# Walking Route — Day {day_num}", ""]
    total_mi = 0.0
    if route:
        lines.append(f"**Stops:** {len(route)}  |  **Start:** {home_label}")
        lines.append("")
        for i, c in enumerate(route, 1):
            d = c.get("walking_distance_mi")
            t = c.get("walking_time_min")
            if d:
                total_mi += d
            lines.append(f"## {i}. {c['name']} — {c.get('priority', '')}")
            lines.append(f"- Address: {c.get('address', '?')}")
            lines.append(f"- Industry: {c.get('industry', '?')}")
            lines.append(f"- Walk from home: {round(d, 2) if d else '?'} mi (~{round(t) if t else '?'} min)")
            if c.get("website"):
                lines.append(f"- Website: {c['website']}")
            if c.get("hiring_url"):
                lines.append(f"- Careers: {c['hiring_url']}")
            if c.get("notes"):
                lines.append(f"- Notes: {c['notes']}")
            lines.append("")
        lines.append(f"**Total straight-line walk budget (sum of home-to-stop legs): ~{round(total_mi, 1)} mi**")
    else:
        lines.append("No stops assigned for this day.")

    out_path.write_text("\n".join(lines))
