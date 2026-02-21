from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from backend.db.models import Event
from backend.extensions import db
from backend.services.vector_service import get_vector_service
from backend.services.vector_store import VectorEventPoint, VectorStore


def _parse_start_local_to_epoch(start_local: str) -> int | None:
    """Parse start_local ISO string to Unix epoch timestamp."""
    try:
        dt = datetime.fromisoformat(start_local)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except (ValueError, AttributeError):
        return None


def _event_to_payload(event: Event) -> dict:
    """Build vector store payload for an event."""
    start_epoch = _parse_start_local_to_epoch(event.start_local) if event.start_local else None

    return {
        "event_id": event.id,
        "title": event.title,
        "start_local": event.start_local,
        "end_local": event.end_local,
        "start_time_epoch": start_epoch,
        "lat": event.lat,
        "lng": event.lng,
        # Legacy flat categories kept for backward compat with existing filters
        "categories": event.categories or [],
        # Vibe taxonomy — used for 11-dim vector matching
        "vibes": event.vibes or [],
        "parent_category": event.parent_category,
    }


def build_event_index(event_ids: list[int] | None = None) -> dict[str, int]:
    """
    Build or rebuild the vector index for events.

    Each event is represented as an 11-dim vibe vector derived from
    its vibes field (set during ingestion by categorize_events.py).
    Events with no vibes get a zero vector and will score 0 against
    any non-zero user vector — effectively invisible to recommendations
    until re-categorised.
    """
    vector_store: VectorStore = current_app.extensions["vector_store"]
    vs = get_vector_service()

    query = db.session.query(Event)
    if event_ids:
        query = query.filter(Event.id.in_(event_ids))

    events = query.order_by(Event.id.asc()).all()

    if not events:
        return {"indexed": 0}

    points: list[VectorEventPoint] = []
    for event in events:
        vector = vs.event_vector(event.vibes or [])
        points.append(
            VectorEventPoint(
                event_id=event.id,
                vector=vector,
                payload=_event_to_payload(event),
            )
        )

    vector_store.upsert_events(points)
    return {"indexed": len(points)}
