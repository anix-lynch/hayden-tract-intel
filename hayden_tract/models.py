from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Industry(str, Enum):
    AI = "AI"
    DATA_INFRASTRUCTURE = "Data Infrastructure"
    SAAS = "SaaS"
    ENTERPRISE_SOFTWARE = "Enterprise Software"
    CYBERSECURITY = "Cybersecurity"
    GAMING = "Gaming"
    CONSUMER_TECH = "Consumer Tech"
    MEDIA = "Media"
    ENTERTAINMENT = "Entertainment"
    ROBOTICS = "Robotics"
    RESTAURANT_TECH = "Restaurant Tech"
    FOOD_TECH = "Food Tech"
    VENTURE_CAPITAL = "Venture Capital"
    HEALTHCARE = "Healthcare"
    ECOMMERCE = "E-commerce"
    OTHER = "Other"


class Priority(str, Enum):
    DREAM = "Dream (★★★★★)"
    GREAT = "Great (★★★★)"
    GOOD = "Good (★★★)"
    LOW = "Low Priority (★★)"
    IGNORE = "Ignore (★)"


class OfficeType(str, Enum):
    HEADQUARTERS = "Headquarters"
    STUDIO_LOT = "Studio Lot"
    SATELLITE_OFFICE = "Satellite Office"
    COWORKING = "Coworking / Shared Office"
    UNKNOWN = "Unknown"


class Company(BaseModel):
    place_id: str
    name: str
    address: str = ""
    lat: float
    lng: float
    website: str | None = None
    phone: str | None = None
    google_types: list[str] = Field(default_factory=list)
    category: str = ""
    industry: Industry = Industry.OTHER
    rating: float | None = None
    user_ratings_total: int | None = None
    business_status: str | None = None

    walking_distance_mi: float | None = None
    walking_time_min: float | None = None
    biking_distance_mi: float | None = None
    biking_time_min: float | None = None
    straight_line_distance_mi: float | None = None
    radius_pass_mi: float | None = None  # which search pass first found it

    office_type: OfficeType = OfficeType.UNKNOWN
    company_size: str | None = None
    hiring_url: str | None = None
    linkedin_url: str | None = None
    notes: str = ""

    career_score: int = 0  # 1-5 raw
    priority: Priority = Priority.IGNORE

    source: str = "google_places"

    class Config:
        use_enum_values = True
