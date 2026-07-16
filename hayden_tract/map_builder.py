from __future__ import annotations

from pathlib import Path

import folium

CATEGORY_COLORS: dict[str, str] = {
    "AI": "red",
    "Data Infrastructure": "darkred",
    "SaaS": "blue",
    "Enterprise Software": "cadetblue",
    "Cybersecurity": "black",
    "Gaming": "purple",
    "Consumer Tech": "orange",
    "Media": "pink",
    "Entertainment": "darkpurple",
    "Robotics": "gray",
    "Restaurant Tech": "green",
    "Food Tech": "lightgreen",
    "Venture Capital": "darkblue",
    "Healthcare": "lightred",
    "E-commerce": "beige",
    "Other": "lightgray",
}


def build_map(
    companies: list[dict], home_lat: float, home_lng: float, out_path: Path, home_label: str = "Home"
) -> None:
    m = folium.Map(location=[home_lat, home_lng], zoom_start=15, tiles="cartodbpositron")

    folium.Marker(
        [home_lat, home_lng],
        popup=f"🏠 {home_label}",
        icon=folium.Icon(color="green", icon="home", prefix="fa"),
    ).add_to(m)

    for radius in (0.5, 1.0, 1.5):
        folium.Circle(
            [home_lat, home_lng],
            radius=radius * 1609.34,
            color="#888",
            weight=1,
            fill=False,
            dash_array="4",
            tooltip=f"{radius} mi",
        ).add_to(m)

    layers: dict[str, folium.FeatureGroup] = {}
    for c in companies:
        industry = c.get("industry", "Other")
        color = CATEGORY_COLORS.get(industry, "lightgray")
        layer = layers.setdefault(industry, folium.FeatureGroup(name=industry))

        popup_html = f"""
        <b>{c['name']}</b><br>
        {c.get('address', '')}<br>
        Priority: {c.get('priority', '')}<br>
        Industry: {industry}<br>
        Walk: {round(c['walking_distance_mi'], 2) if c.get('walking_distance_mi') else '?'} mi
        ({round(c['walking_time_min']) if c.get('walking_time_min') else '?'} min)<br>
        Bike: {round(c['biking_distance_mi'], 2) if c.get('biking_distance_mi') else '?'} mi
        ({round(c['biking_time_min']) if c.get('biking_time_min') else '?'} min)<br>
        {'<a href="' + c['website'] + '" target="_blank">Website</a><br>' if c.get('website') else ''}
        {'<a href="' + c['hiring_url'] + '" target="_blank">Careers</a><br>' if c.get('hiring_url') else ''}
        {'<a href="' + c['linkedin_url'] + '" target="_blank">LinkedIn</a><br>' if c.get('linkedin_url') else ''}
        """
        folium.CircleMarker(
            [c["lat"], c["lng"]],
            radius=6,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=c["name"],
        ).add_to(layer)

    for layer in layers.values():
        layer.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out_path))
