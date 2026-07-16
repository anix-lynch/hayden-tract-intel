from __future__ import annotations

from pathlib import Path

import pandas as pd


def generate_stats_markdown(companies: list[dict], out_path: Path) -> str:
    df = pd.DataFrame(companies)
    if df.empty:
        out_path.write_text("# Statistics\n\nNo companies discovered yet.\n")
        return "No companies discovered yet."

    lines = ["# Hayden Tract Career Intelligence — Statistics", ""]

    lines.append(f"**Total companies discovered:** {len(df)}")
    if "walking_distance_mi" in df and df["walking_distance_mi"].notna().any():
        lines.append(f"**Average walking distance:** {df['walking_distance_mi'].mean():.2f} mi")
    lines.append("")

    lines.append("## Companies by Category")
    lines.append("")
    for cat, count in df["industry"].value_counts().items():
        lines.append(f"- {cat}: {count}")
    lines.append("")

    def _top(df_filtered: pd.DataFrame, n: int, title: str) -> list[str]:
        block = [f"## {title}", ""]
        top = df_filtered.sort_values(
            ["career_score", "rating"], ascending=[False, False], na_position="last"
        ).head(n)
        for _, row in top.iterrows():
            block.append(f"- {row['name']} ({row.get('priority', '')}) — {row.get('address', '')}")
        block.append("")
        return block

    lines += _top(df, 20, "Top 20 AI Companies")[:1] if False else []
    lines += _top(df[df["industry"] == "AI"], 20, "Top 20 AI Companies")
    lines += _top(df[df["industry"] == "Gaming"], 20, "Top 20 Gaming Companies")
    lines += _top(df[df["career_score"] >= 4], 20, "Top 20 Overall Startups / Dream+Great")

    lines.append("## Largest Employers (by known company_size)")
    lines.append("")
    sized = df[df["company_size"].notna()] if "company_size" in df else df.iloc[0:0]
    for _, row in sized.iterrows():
        lines.append(f"- {row['name']}: {row['company_size']}")
    lines.append("")

    lines.append("## Most Likely to Hire Data Engineers")
    lines.append("")
    de_industries = {"AI", "Data Infrastructure", "SaaS", "Enterprise Software", "Gaming", "Restaurant Tech"}
    de = df[df["industry"].isin(de_industries) & (df["career_score"] >= 3)]
    for _, row in de.sort_values("career_score", ascending=False).head(20).iterrows():
        lines.append(f"- {row['name']} ({row['industry']}, {row.get('priority', '')})")
    lines.append("")

    lines.append("## Most Likely to Hire AI Engineers")
    lines.append("")
    ai_industries = {"AI", "Consumer Tech", "Data Infrastructure", "Robotics"}
    ai = df[df["industry"].isin(ai_industries) & (df["career_score"] >= 3)]
    for _, row in ai.sort_values("career_score", ascending=False).head(20).iterrows():
        lines.append(f"- {row['name']} ({row['industry']}, {row.get('priority', '')})")
    lines.append("")

    text = "\n".join(lines)
    out_path.write_text(text)
    return text
