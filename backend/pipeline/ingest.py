from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import func

from backend.db.models import Event
from backend.extensions import db
from backend.pipeline.schema import EventRecord

# Maps Google Places API types → canonical vibes.
# Used to auto-populate vibes when a record has no vibes but has Places-style categories.
_PLACES_TYPE_TO_VIBES: dict[str, list[str]] = {
    # Active & Outdoors
    "park": ["Active & Outdoors"],
    "national_park": ["Active & Outdoors", "Travel"],
    "nature_preserve": ["Active & Outdoors"],
    "botanical_garden": ["Active & Outdoors", "Culture"],
    "athletic_field": ["Active & Outdoors"],
    "sports_complex": ["Active & Outdoors"],
    "sports_activity_location": ["Active & Outdoors"],
    "swimming_pool": ["Active & Outdoors", "Health"],
    "golf_course": ["Active & Outdoors"],
    "tennis_court": ["Active & Outdoors", "Health"],
    "skateboard_park": ["Active & Outdoors", "Fun & Games"],
    "stadium": ["Active & Outdoors", "Social"],
    "arena": ["Active & Outdoors", "Social"],
    "ferris_wheel": ["Fun & Games", "Active & Outdoors"],
    # Culture
    "museum": ["Culture"],
    "art_museum": ["Culture"],
    "history_museum": ["Culture"],
    "historical_landmark": ["Culture"],
    "historical_place": ["Culture"],
    "tourist_attraction": ["Culture", "Social"],
    "sculpture": ["Culture"],
    "zoo": ["Culture", "Fun & Games"],
    "performing_arts_theater": ["Culture", "Nightlife"],
    "library": ["Culture", "Chill & Study"],
    # Food & Drink
    "restaurant": ["Food & Drink"],
    "american_restaurant": ["Food & Drink"],
    "barbecue_restaurant": ["Food & Drink"],
    "breakfast_restaurant": ["Food & Drink"],
    "brunch_restaurant": ["Food & Drink"],
    "hamburger_restaurant": ["Food & Drink"],
    "caribbean_restaurant": ["Food & Drink"],
    "deli": ["Food & Drink"],
    "diner": ["Food & Drink"],
    "family_restaurant": ["Food & Drink"],
    "fast_food_restaurant": ["Food & Drink"],
    "fine_dining_restaurant": ["Food & Drink"],
    "hot_dog_restaurant": ["Food & Drink"],
    "mexican_restaurant": ["Food & Drink"],
    "middle_eastern_restaurant": ["Food & Drink"],
    "persian_restaurant": ["Food & Drink"],
    "seafood_restaurant": ["Food & Drink"],
    "steak_house": ["Food & Drink"],
    "cafe": ["Food & Drink", "Chill & Study"],
    "bakery": ["Food & Drink"],
    "snack_bar": ["Food & Drink"],
    "food_court": ["Food & Drink"],
    "food_store": ["Food & Drink"],
    "grocery_store": ["Food & Drink", "Shopping"],
    "supermarket": ["Food & Drink", "Shopping"],
    "health_food_store": ["Food & Drink", "Health"],
    "market": ["Food & Drink", "Shopping"],
    "meal_takeaway": ["Food & Drink"],
    # Nightlife
    "bar": ["Nightlife", "Food & Drink"],
    "cocktail_bar": ["Nightlife", "Food & Drink"],
    "beer_garden": ["Nightlife", "Food & Drink"],
    "lounge_bar": ["Nightlife", "Food & Drink"],
    "sports_bar": ["Nightlife", "Food & Drink"],
    "wine_bar": ["Nightlife", "Food & Drink"],
    "night_club": ["Nightlife"],
    "karaoke": ["Nightlife", "Fun & Games"],
    # Fun & Games
    "amusement_center": ["Fun & Games"],
    "bowling_alley": ["Fun & Games"],
    "movie_theater": ["Fun & Games", "Culture"],
    "video_arcade": ["Fun & Games"],
    "event_venue": ["Social", "Fun & Games"],
    "wedding_venue": ["Social"],
    # Health
    "gym": ["Health", "Active & Outdoors"],
    "fitness_center": ["Health", "Active & Outdoors"],
    "yoga_studio": ["Health"],
    "spa": ["Health"],
    "sauna": ["Health"],
    "public_bath": ["Health"],
    "tanning_studio": ["Health"],
    "sports_coaching": ["Health", "Active & Outdoors"],
    "sports_school": ["Health", "Active & Outdoors"],
    # Shopping
    "shopping_mall": ["Shopping"],
    "store": ["Shopping"],
    "clothing_store": ["Shopping"],
    "womens_clothing_store": ["Shopping"],
    "electronics_store": ["Shopping"],
    "jewelry_store": ["Shopping"],
    "shoe_store": ["Shopping"],
    "book_store": ["Shopping", "Chill & Study"],
    "gift_shop": ["Shopping"],
    "toy_store": ["Shopping", "Fun & Games"],
    "home_goods_store": ["Shopping"],
    "home_improvement_store": ["Shopping"],
    "hardware_store": ["Shopping"],
    "furniture_store": ["Shopping"],
    "sporting_goods_store": ["Shopping", "Active & Outdoors"],
    "cosmetics_store": ["Shopping"],
    "florist": ["Shopping"],
    "department_store": ["Shopping"],
    "liquor_store": ["Shopping", "Food & Drink"],
    "convenience_store": ["Shopping"],
    "drugstore": ["Shopping"],
    # Travel
    "hotel": ["Travel"],
    "lodging": ["Travel"],
    # Social
    "place_of_worship": ["Social"],
    "mosque": ["Social"],
}


def _to_float(value: Any) -> float | None:
    """Convert value to float if possible"""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _as_categories(raw: Any) -> list[str]:
    """Extract categories from various formats"""
    if raw is None:
        return []
    if isinstance(raw, str):
        # Comma-separated string
        values = [part.strip() for part in raw.split(",")]
        return [v for v in values if v]
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []


def _normalize_row(row: dict[str, Any], source_name: str | None = None) -> EventRecord | None:
    """
    Normalize a row from JSON into an EventRecord.
    Expected input format matches api/atlanta_events_categorized.json:
    {
        "title": "...",
        "description": "...",
        "start_local": "2026-02-23T18:00:00",
        "end_local": "2026-02-23T21:00:00",
        "location": [-84.413832, 33.7459405],  # [lng, lat]
        "categories": ["Conference", "Sports Club"]
    }
    """
    title = (row.get("title") or "").strip()
    if not title:
        return None

    # Support both "start_local" (Atlanta data) and "start_time" (sample data)
    start_local = (row.get("start_local") or row.get("start_time") or "").strip()
    if not start_local:
        return None

    end_local = (row.get("end_local") or row.get("end_time") or "").strip() or None
    description = (row.get("description") or "").strip() or None

    # Extract lat/lng. Default format is [lng, lat] but Google Places exports
    # use [lat, lng]. Detect the order: if the first value is smaller in absolute
    # magnitude it's almost certainly latitude (US cities: lat ~25-50, lng ~-65 to -125).
    location = row.get("location")
    lat = None
    lng = None
    if isinstance(location, list) and len(location) >= 2:
        val0 = _to_float(location[0])
        val1 = _to_float(location[1])
        if val0 is not None and val1 is not None:
            if abs(val0) < abs(val1):
                # [lat, lng] order (Google Places style)
                lat, lng = val0, val1
            else:
                # [lng, lat] order (standard pipeline style)
                lng, lat = val0, val1

    categories = _as_categories(row.get("categories"))

    # v3 taxonomy fields: vibes (list) and parent_category (str)
    vibes = _as_categories(row.get("vibes"))
    parent_category = (row.get("parent_category") or "").strip() or None

    # If no vibes were supplied, try to derive them from Google Places category types.
    if not vibes and categories:
        derived: dict[str, None] = {}  # ordered dedup
        for cat in categories:
            for vibe in _PLACES_TYPE_TO_VIBES.get(cat, []):
                derived[vibe] = None
        vibes = list(derived.keys())

    record = EventRecord(
        title=title,
        description=description,
        start_local=start_local,
        end_local=end_local,
        lat=lat,
        lng=lng,
        categories=categories,
        vibes=vibes,
        parent_category=parent_category,
        external_id=row.get("event_id") or row.get("id") or row.get("external_id"),
        source=source_name,
    )

    return record


def _load_rows(source_path: str) -> list[dict[str, Any]]:
    """Load rows from JSON file"""
    path = Path(source_path)
    if not path.exists():
        raise FileNotFoundError(f"Source file does not exist: {source_path}")

    suffix = path.suffix.lower()
    if suffix != ".json":
        raise ValueError("Only .json sources are supported for the simplified pipeline")

    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("events")
        if not isinstance(items, list):
            raise ValueError("JSON object must include an 'events' array")
        return [dict(item) for item in items]
    if isinstance(raw, list):
        return [dict(item) for item in raw]
    raise ValueError("JSON root must be an array or an object with 'events'")


def _find_duplicate(record: EventRecord) -> Event | None:
    """Find duplicate event by hash"""
    event_hash = record.canonical_hash()
    return db.session.query(Event).filter_by(event_hash=event_hash).one_or_none()


def ingest_source(
    source_path: str,
    source_name: str | None = None,
) -> dict[str, int]:
    """
    Ingest events from a JSON file into the database.

    Args:
        source_path: Path to JSON file with events
        source_name: Optional source identifier

    Returns:
        Dict with counts: {"inserted": X, "updated": Y, "skipped": Z}
    """
    rows = _load_rows(source_path)

    inserted = 0
    updated = 0
    skipped = 0

    for row in rows:
        record = _normalize_row(row, source_name=source_name)
        if record is None:
            skipped += 1
            continue

        event_hash = record.canonical_hash()
        existing = _find_duplicate(record)

        if existing is None:
            # Insert new event
            event = Event(
                event_hash=event_hash,
                title=record.title,
                description=record.description,
                start_local=record.start_local,
                end_local=record.end_local,
                lat=record.lat,
                lng=record.lng,
                categories=record.categories,
                vibes=record.vibes,
                parent_category=record.parent_category,
                external_id=str(record.external_id) if record.external_id else None,
                source=record.source,
            )
            db.session.add(event)
            inserted += 1
            continue

        # Update existing event
        existing.title = record.title
        existing.description = record.description
        existing.start_local = record.start_local
        existing.end_local = record.end_local
        existing.lat = record.lat
        existing.lng = record.lng
        existing.categories = record.categories
        existing.vibes = record.vibes
        existing.parent_category = record.parent_category
        existing.external_id = str(record.external_id) if record.external_id else existing.external_id
        existing.source = record.source or existing.source
        updated += 1

    db.session.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def ingest_events(
    rows: list[dict[str, Any]],
    source_name: str | None = None,
) -> dict[str, int]:
    """
    Ingest events from a list of dicts (for programmatic use).
    Same logic as ingest_source but accepts data directly instead of a file path.
    """
    inserted = 0
    updated = 0
    skipped = 0

    for row in rows:
        record = _normalize_row(row, source_name=source_name)
        if record is None:
            skipped += 1
            continue

        event_hash = record.canonical_hash()
        existing = _find_duplicate(record)

        if existing is None:
            event = Event(
                event_hash=event_hash,
                title=record.title,
                description=record.description,
                start_local=record.start_local,
                end_local=record.end_local,
                lat=record.lat,
                lng=record.lng,
                categories=record.categories,
                vibes=record.vibes,
                parent_category=record.parent_category,
                external_id=str(record.external_id) if record.external_id else None,
                source=record.source,
            )
            db.session.add(event)
            inserted += 1
        else:
            existing.title = record.title
            existing.description = record.description
            existing.start_local = record.start_local
            existing.end_local = record.end_local
            existing.lat = record.lat
            existing.lng = record.lng
            existing.categories = record.categories
            existing.vibes = record.vibes
            existing.parent_category = record.parent_category
            existing.external_id = str(record.external_id) if record.external_id else existing.external_id
            existing.source = record.source or existing.source
            updated += 1

    db.session.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def event_count() -> int:
    """Return total count of events in database"""
    return int(db.session.query(func.count(Event.id)).scalar() or 0)
