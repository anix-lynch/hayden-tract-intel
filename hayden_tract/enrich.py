"""Industry classification + career scoring.

Two layers:
1. CURATED_ANCHORS — known Hayden Tract / Culver City employers where generic
   Places `types` tags don't capture what the company actually does. Hand-verified.
2. Keyword/type heuristics for everything else discovered by the API.
"""
from __future__ import annotations

from hayden_tract.models import Company, Industry, OfficeType, Priority

# name-substring (lowercased) -> overrides
CURATED_ANCHORS: dict[str, dict] = {
    "sony pictures": {
        "industry": Industry.ENTERTAINMENT,
        "office_type": OfficeType.STUDIO_LOT,
        "company_size": "10000+",
        "notes": "Major studio lot; data/analytics + some ML teams (recommendation, ad-tech).",
        "hiring_url": "https://www.sonypictures.com/corp/careers",
        "score": 3,
    },
    "apple": {
        "industry": Industry.CONSUMER_TECH,
        "office_type": OfficeType.SATELLITE_OFFICE,
        "company_size": "10000+",
        "notes": "Culver City office — heavy media/ML (Apple TV+, Music) engineering.",
        "hiring_url": "https://jobs.apple.com",
        "score": 5,
    },
    "tiktok": {
        "industry": Industry.CONSUMER_TECH,
        "office_type": OfficeType.SATELLITE_OFFICE,
        "company_size": "10000+",
        "notes": "Recommendation/data engineering heavy; large LA hub.",
        "hiring_url": "https://careers.tiktok.com",
        "score": 5,
    },
    "pinterest": {
        "industry": Industry.AI,
        "office_type": OfficeType.SATELLITE_OFFICE,
        "company_size": "1000-5000",
        "notes": "ML/ranking + data infra teams; LA office.",
        "hiring_url": "https://www.pinterestcareers.com",
        "score": 5,
    },
    "chownow": {
        "industry": Industry.RESTAURANT_TECH,
        "office_type": OfficeType.HEADQUARTERS,
        "company_size": "200-500",
        "notes": "Restaurant ordering SaaS HQ'd in Hayden Tract — real analytics/data eng needs.",
        "hiring_url": "https://www.chownow.com/careers",
        "score": 4,
    },
    "scopely": {
        "industry": Industry.GAMING,
        "office_type": OfficeType.HEADQUARTERS,
        "company_size": "1000-5000",
        "notes": "Mobile gaming HQ — strong data engineering/analytics org (live-ops telemetry).",
        "hiring_url": "https://www.scopely.com/careers",
        "score": 5,
    },
}

INDUSTRY_KEYWORDS: dict[Industry, list[str]] = {
    Industry.AI: ["artificial intelligence", " ai ", "machine learning", "ml studio", "ai lab"],
    Industry.DATA_INFRASTRUCTURE: ["data platform", "data infrastructure", "analytics platform"],
    Industry.CYBERSECURITY: ["security", "cyber", "infosec"],
    Industry.GAMING: ["games", "gaming", "studios interactive", "game studio"],
    Industry.MEDIA: ["media", "productions", "pictures", "films", "broadcast"],
    Industry.ENTERTAINMENT: ["entertainment", "studio lot", "television"],
    Industry.ROBOTICS: ["robotics", "automation"],
    Industry.RESTAURANT_TECH: ["restaurant tech", "pos systems", "ordering platform"],
    Industry.FOOD_TECH: ["food tech", "kitchen", "delivery"],
    Industry.VENTURE_CAPITAL: ["ventures", "capital", "venture partners"],
    Industry.HEALTHCARE: ["health", "medical", "clinic", "biotech"],
    Industry.ECOMMERCE: ["ecommerce", "e-commerce", "marketplace"],
    Industry.SAAS: ["software", "saas", "platform inc"],
    Industry.ENTERPRISE_SOFTWARE: ["enterprise", "b2b software"],
}

TYPE_TO_INDUSTRY: dict[str, Industry] = {
    "television_studio": Industry.MEDIA,
    "corporate_office": Industry.OTHER,
    "business_center": Industry.OTHER,
}

# Places tagged `coworking_space` are shared buildings, not single employers — Google applies
# the tag broadly (WeWork, but also wellness suites, event venues renting desks). Don't force
# an industry guess; just flag it so the CRM/notes make the ambiguity visible.
COWORKING_OPERATOR_KEYWORDS = ["wework", "regus", "blankspaces", "industrious", "spaces", "the__", "intersectionsla"]

# Places API sometimes geocodes a raw text-search query to a bare address/administrative
# component instead of a real business. These aren't companies — drop them before scoring.
NON_BUSINESS_TYPES = {
    "street_address",
    "subpremise",
    "premise",
    "route",
    "postal_code",
    "locality",
    "political",
    "plus_code",
    "administrative_area_level_1",
    "administrative_area_level_2",
}


def is_real_business(company: Company) -> bool:
    types = set(company.google_types)
    if not types:
        return True  # OSM/manual entries without Google types pass through
    return not types.issubset(NON_BUSINESS_TYPES)

# Priority weighting: target engineering lanes (Data/AI/ML/Platform/FDE/DevRel) score higher.
ENG_FRIENDLY_INDUSTRIES = {
    Industry.AI: 5,
    Industry.DATA_INFRASTRUCTURE: 5,
    Industry.SAAS: 4,
    Industry.ENTERPRISE_SOFTWARE: 4,
    Industry.CYBERSECURITY: 4,
    Industry.GAMING: 4,
    Industry.CONSUMER_TECH: 4,
    Industry.ROBOTICS: 4,
    Industry.RESTAURANT_TECH: 4,
    Industry.FOOD_TECH: 3,
    Industry.ECOMMERCE: 3,
    Industry.MEDIA: 3,
    Industry.ENTERTAINMENT: 3,
    Industry.HEALTHCARE: 3,
    Industry.VENTURE_CAPITAL: 2,
    Industry.OTHER: 2,
}


def classify_industry(company: Company) -> Industry:
    name_lower = company.name.lower()
    for anchor, override in CURATED_ANCHORS.items():
        if anchor in name_lower:
            return override["industry"]

    if "coworking_space" in company.google_types:
        # A named operator brand IS the employer; an unbranded shared suite is not.
        if any(kw in name_lower for kw in COWORKING_OPERATOR_KEYWORDS):
            return Industry.SAAS
        return Industry.OTHER

    for gtype in company.google_types:
        if gtype in TYPE_TO_INDUSTRY and TYPE_TO_INDUSTRY[gtype] != Industry.OTHER:
            return TYPE_TO_INDUSTRY[gtype]

    for industry, keywords in INDUSTRY_KEYWORDS.items():
        if any(kw in name_lower for kw in keywords):
            return industry

    return Industry.OTHER


def score_company(company: Company) -> int:
    """1-5 raw score. Curated anchors win outright; else derive from industry + size signal."""
    name_lower = company.name.lower()
    for anchor, override in CURATED_ANCHORS.items():
        if anchor in name_lower:
            return override["score"]

    industry = Industry(company.industry) if isinstance(company.industry, str) else company.industry
    base = ENG_FRIENDLY_INDUSTRIES.get(industry, 2)

    # Small nudge: a Google rating + healthy review count implies a real, active business
    # (vs. a shell/registered-agent address), which matters for walk-in / cold-outreach viability.
    if company.rating and company.user_ratings_total and company.user_ratings_total >= 20:
        base = min(5, base + 1) if base < 4 else base

    return max(1, min(5, base))


SCORE_TO_PRIORITY: dict[int, Priority] = {
    5: Priority.DREAM,
    4: Priority.GREAT,
    3: Priority.GOOD,
    2: Priority.LOW,
    1: Priority.IGNORE,
}


def enrich_company(company: Company) -> Company:
    industry = classify_industry(company)
    company.industry = industry
    company.category = company.google_types[0] if company.google_types else industry.value

    name_lower = company.name.lower()
    matched_anchor = False
    for anchor, override in CURATED_ANCHORS.items():
        if anchor in name_lower:
            company.office_type = override["office_type"]
            company.company_size = override["company_size"]
            company.notes = override["notes"]
            company.hiring_url = override.get("hiring_url")
            matched_anchor = True
            break

    if not matched_anchor and "coworking_space" in company.google_types:
        company.office_type = OfficeType.COWORKING
        if not any(kw in name_lower for kw in COWORKING_OPERATOR_KEYWORDS):
            company.notes = "Shared workspace — actual tenant companies not resolved by Places API; treat address as a lead to walk in and ask, not a single employer."

    score = score_company(company)
    company.career_score = score
    company.priority = SCORE_TO_PRIORITY[score]
    return company
