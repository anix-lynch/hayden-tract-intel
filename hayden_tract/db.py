from __future__ import annotations

import sqlite3
from pathlib import Path

from hayden_tract.models import Company

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    place_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    address TEXT,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    website TEXT,
    phone TEXT,
    google_types TEXT,
    category TEXT,
    industry TEXT,
    rating REAL,
    user_ratings_total INTEGER,
    business_status TEXT,
    walking_distance_mi REAL,
    walking_time_min REAL,
    biking_distance_mi REAL,
    biking_time_min REAL,
    straight_line_distance_mi REAL,
    radius_pass_mi REAL,
    office_type TEXT,
    company_size TEXT,
    hiring_url TEXT,
    linkedin_url TEXT,
    notes TEXT,
    career_score INTEGER,
    priority TEXT,
    source TEXT
);

CREATE TABLE IF NOT EXISTS crm (
    company TEXT PRIMARY KEY,
    applied TEXT DEFAULT '',
    interview TEXT DEFAULT '',
    recruiter TEXT DEFAULT '',
    linkedin_contact TEXT DEFAULT '',
    status TEXT DEFAULT 'Not Started',
    last_contact TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    priority TEXT DEFAULT ''
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    return conn


def upsert_companies(conn: sqlite3.Connection, companies: list[Company]) -> None:
    rows = []
    for c in companies:
        rows.append(
            (
                c.place_id,
                c.name,
                c.address,
                c.lat,
                c.lng,
                c.website,
                c.phone,
                ",".join(c.google_types),
                c.category,
                c.industry if isinstance(c.industry, str) else c.industry.value,
                c.rating,
                c.user_ratings_total,
                c.business_status,
                c.walking_distance_mi,
                c.walking_time_min,
                c.biking_distance_mi,
                c.biking_time_min,
                c.straight_line_distance_mi,
                c.radius_pass_mi,
                c.office_type if isinstance(c.office_type, str) else c.office_type.value,
                c.company_size,
                c.hiring_url,
                c.linkedin_url,
                c.notes,
                c.career_score,
                c.priority if isinstance(c.priority, str) else c.priority.value,
                c.source,
            )
        )
    conn.executemany(
        """
        INSERT INTO companies VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(place_id) DO UPDATE SET
            name=excluded.name, address=excluded.address, lat=excluded.lat, lng=excluded.lng,
            website=excluded.website, phone=excluded.phone, google_types=excluded.google_types,
            category=excluded.category, industry=excluded.industry, rating=excluded.rating,
            user_ratings_total=excluded.user_ratings_total, business_status=excluded.business_status,
            walking_distance_mi=excluded.walking_distance_mi, walking_time_min=excluded.walking_time_min,
            biking_distance_mi=excluded.biking_distance_mi, biking_time_min=excluded.biking_time_min,
            straight_line_distance_mi=excluded.straight_line_distance_mi,
            radius_pass_mi=MIN(companies.radius_pass_mi, excluded.radius_pass_mi),
            office_type=excluded.office_type, company_size=excluded.company_size,
            hiring_url=excluded.hiring_url, linkedin_url=excluded.linkedin_url, notes=excluded.notes,
            career_score=excluded.career_score, priority=excluded.priority, source=excluded.source
        """,
        rows,
    )
    conn.commit()


def seed_crm(conn: sqlite3.Connection) -> int:
    """Seed CRM rows for every non-Ignore company that isn't already tracked."""
    cur = conn.execute(
        "SELECT name, priority FROM companies WHERE priority != 'Ignore (★)' ORDER BY career_score DESC, name"
    )
    inserted = 0
    for name, priority in cur.fetchall():
        res = conn.execute(
            "INSERT OR IGNORE INTO crm (company, priority) VALUES (?, ?)", (name, priority)
        )
        inserted += res.rowcount
    conn.commit()
    return inserted


def fetch_all_companies(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    cur = conn.execute("SELECT * FROM companies ORDER BY career_score DESC, name")
    return [dict(r) for r in cur.fetchall()]


def fetch_crm(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    cur = conn.execute("SELECT * FROM crm ORDER BY priority, company")
    return [dict(r) for r in cur.fetchall()]
