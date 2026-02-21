from __future__ import annotations

from datetime import datetime, timezone
import csv
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import func

from backend.db.models import Event
from backend.extensions import db
from backend.pipeline.schema import EventRecord
from backend.services.embedding_service import extract_interest_profile


def _parse_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.isdigit():
            return datetime.fromtimestamp(float(text), tz=timezone.utc)
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            pass
    return None


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace("$", "")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _as_tags(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        values = [part.strip().lower() for part in raw.split(",")]
        return sorted({v for v in values if v})
    if isinstance(raw, list):
        return sorted({str(item).strip().lower() for item in raw if str(item).strip()})
    return []


def _normalize_row(row: dict[str, Any], source_name: str | None = None) -> EventRecord | None:
    title = (row.get("title") or row.get("name") or "").strip()
    if not title:
        return None

    start_time = _parse_datetime(row.get("start_time") or row.get("start") or row.get("date"))
    if not start_time:
        return None

    end_time = _parse_datetime(row.get("end_time") or row.get("end"))

    location = row.get("location")
    venue_name = row.get("venue") or row.get("venue_name")
    address = row.get("address")
    city = row.get("city")
    state = row.get("state")
    country = row.get("country")
    postal_code = row.get("postal_code") or row.get("zip")

    if isinstance(location, dict):
        venue_name = venue_name or location.get("venue") or location.get("name")
        address = address or location.get("address")
        city = city or location.get("city")
        state = state or location.get("state")
        country = country or location.get("country")
        postal_code = postal_code or location.get("postal_code") or location.get("zip")

    price = row.get("price")
    price_min = _to_float(row.get("price_min"))
    price_max = _to_float(row.get("price_max"))

    if isinstance(price, dict):
        price_min = price_min if price_min is not None else _to_float(price.get("min"))
        price_max = price_max if price_max is not None else _to_float(price.get("max"))
    elif price_min is None and price_max is None:
        value = _to_float(price)
        price_min = value
        price_max = value

    tags = _as_tags(row.get("tags"))
    category = (row.get("category") or "").strip().lower() or None

    lat = _to_float(row.get("lat") or row.get("latitude"))
    lng = _to_float(row.get("lng") or row.get("longitude") or row.get("lon"))

    description = (row.get("description") or row.get("details") or "").strip() or None

    record = EventRecord(
        title=title,
        description=description,
        start_time=start_time,
        end_time=end_time,
        venue_name=str(venue_name).strip() if venue_name else None,
        address=str(address).strip() if address else None,
        city=str(city).strip() if city else None,
        state=str(state).strip() if state else None,
        country=str(country).strip() if country else None,
        postal_code=str(postal_code).strip() if postal_code else None,
        lat=lat,
        lng=lng,
        price_min=price_min,
        price_max=price_max,
        currency=(row.get("currency") or "USD").strip().upper(),
        category=category,
        tags=tags,
        external_id=(row.get("event_id") or row.get("id") or row.get("external_id")),
        source=source_name,
    )

    return enrich_record(record)


def enrich_record(record: EventRecord, enable_gemini: bool = False) -> EventRecord:
    text = " ".join(filter(None, [record.title, record.description or "", " ".join(record.tags)]))
    profile = extract_interest_profile(text, record.tags, enable_gemini=enable_gemini)
    merged_tags = sorted(set(record.tags).union(profile.tags))

    category = record.category
    if not category and profile.tags:
        category = profile.tags[0]

    lat = record.lat
    lng = record.lng
    if lat is None or lng is None:
        lat, lng = stub_geocode(record.address, record.city, record.state)

    record.tags = merged_tags
    record.category = category
    record.lat = lat
    record.lng = lng
    return record


def stub_geocode(address: str | None, city: str | None, state: str | None) -> tuple[float | None, float | None]:
    key = "|".join(filter(None, [(address or "").lower(), (city or "").lower(), (state or "").lower()]))
    if not key:
        return None, None

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    lat_seed = int.from_bytes(digest[0:4], byteorder="big", signed=False)
    lng_seed = int.from_bytes(digest[4:8], byteorder="big", signed=False)

    lat = (lat_seed / 0xFFFFFFFF) * 180.0 - 90.0
    lng = (lng_seed / 0xFFFFFFFF) * 360.0 - 180.0
    return round(lat, 6), round(lng, 6)


def _load_rows(source_path: str) -> list[dict[str, Any]]:
    path = Path(source_path)
    if not path.exists():
        raise FileNotFoundError(f"Source file does not exist: {source_path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            items = raw.get("events")
            if not isinstance(items, list):
                raise ValueError("JSON object must include an 'events' array")
            return [dict(item) for item in items]
        if isinstance(raw, list):
            return [dict(item) for item in raw]
        raise ValueError("JSON root must be an array or an object with 'events'")

    if suffix == ".csv":
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            return [dict(row) for row in reader]

    raise ValueError("Only .json and .csv sources are supported")


def _find_fuzzy_duplicate(record: EventRecord) -> Event | None:
    day_start = datetime(
        record.start_time.year,
        record.start_time.month,
        record.start_time.day,
        tzinfo=record.start_time.tzinfo,
    )
    day_end = day_start.replace(hour=23, minute=59, second=59)

    candidates = (
        db.session.query(Event)
        .filter(Event.start_time >= day_start)
        .filter(Event.start_time <= day_end)
        .all()
    )

    target_title = record.title.strip().lower()
    target_venue = (record.venue_name or "").strip().lower()

    for candidate in candidates:
        candidate_title = (candidate.title or "").strip().lower()
        candidate_venue = (candidate.venue_name or "").strip().lower()
        title_similarity = SequenceMatcher(None, target_title, candidate_title).ratio()

        if title_similarity >= 0.92 and target_venue == candidate_venue:
            return candidate

    return None


def ingest_source(
    source_path: str,
    source_name: str | None = None,
    enable_gemini: bool = False,
) -> dict[str, int]:
    rows = _load_rows(source_path)

    inserted = 0
    updated = 0
    skipped = 0

    for row in rows:
        record = _normalize_row(row, source_name=source_name)
        if record is None:
            skipped += 1
            continue

        record = enrich_record(record, enable_gemini=enable_gemini)
        event_hash = record.canonical_hash()

        existing = db.session.query(Event).filter_by(event_hash=event_hash).one_or_none()
        if existing is None:
            existing = _find_fuzzy_duplicate(record)

        if existing is None:
            event = Event(
                event_hash=event_hash,
                title=record.title,
                description=record.description,
                start_time=record.start_time,
                end_time=record.end_time,
                venue_name=record.venue_name,
                address=record.address,
                city=record.city,
                state=record.state,
                country=record.country,
                postal_code=record.postal_code,
                lat=record.lat,
                lng=record.lng,
                price_min=record.price_min,
                price_max=record.price_max,
                currency=record.currency,
                category=record.category,
                tags=record.tags,
                external_id=str(record.external_id) if record.external_id else None,
                source=record.source,
            )
            db.session.add(event)
            inserted += 1
            continue

        existing.title = record.title
        existing.description = record.description
        existing.start_time = record.start_time
        existing.end_time = record.end_time
        existing.venue_name = record.venue_name
        existing.address = record.address
        existing.city = record.city
        existing.state = record.state
        existing.country = record.country
        existing.postal_code = record.postal_code
        existing.lat = record.lat
        existing.lng = record.lng
        existing.price_min = record.price_min
        existing.price_max = record.price_max
        existing.currency = record.currency
        existing.category = record.category
        existing.tags = record.tags
        existing.external_id = str(record.external_id) if record.external_id else existing.external_id
        existing.source = record.source or existing.source
        updated += 1

    db.session.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def event_count() -> int:
    return int(db.session.query(func.count(Event.id)).scalar() or 0)
