from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from backend.db.models import Event
from backend.extensions import db
from backend.services.embedding_service import build_event_text, deterministic_embedding
from backend.services.vector_store import VectorEventPoint, VectorStore


def _parse_start_local_to_epoch(start_local: str) -> int | None:
    """Parse start_local ISO string to Unix epoch timestamp"""
    try:
        dt = datetime.fromisoformat(start_local)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except (ValueError, AttributeError):
        return None


def _event_to_payload(event: Event) -> dict:
    """Build simplified payload for vector store"""
    start_epoch = _parse_start_local_to_epoch(event.start_local) if event.start_local else None

    return {
        "event_id": event.id,
        "title": event.title,
        "start_local": event.start_local,
        "end_local": event.end_local,
        "start_time_epoch": start_epoch,
        "lat": event.lat,
        "lng": event.lng,
        "categories": event.categories or [],
    }


def build_event_index(event_ids: list[int] | None = None) -> dict[str, int]:
    """Build or update vector index for events using category-based embeddings"""
    vector_store: VectorStore = current_app.extensions["vector_store"]
    dim = int(current_app.config["EMBEDDING_DIM"])

    query = db.session.query(Event)
    if event_ids:
        query = query.filter(Event.id.in_(event_ids))

    events = query.order_by(Event.id.asc()).all()

    points: list[VectorEventPoint] = []
    for event in events:
        # Build embedding text from categories only
        text = build_event_text(event)
        vector = deterministic_embedding(text, dim)
        points.append(VectorEventPoint(event_id=event.id, vector=vector, payload=_event_to_payload(event)))

    vector_store.upsert_events(points)
    return {"indexed": len(points)}
