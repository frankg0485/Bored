from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from backend.db.models import Event
from backend.extensions import db
from backend.services.embedding_service import build_event_text, deterministic_embedding
from backend.services.vector_store import VectorEventPoint, VectorStore


def _event_to_payload(event: Event) -> dict:
    start_epoch = int(event.start_time.timestamp()) if event.start_time else None
    return {
        "event_id": event.id,
        "start_time_epoch": start_epoch,
        "price_min": event.price_min,
        "price_max": event.price_max,
        "tags": event.tags or [],
        "lat": event.lat,
        "lng": event.lng,
        "category": event.category,
        "title": event.title,
    }


def build_event_index(event_ids: list[int] | None = None, upcoming_only: bool = False) -> dict[str, int]:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    dim = int(current_app.config["EMBEDDING_DIM"])

    query = db.session.query(Event)
    if event_ids:
        query = query.filter(Event.id.in_(event_ids))
    if upcoming_only:
        now = datetime.now(timezone.utc)
        query = query.filter(Event.start_time >= now)

    events = query.order_by(Event.id.asc()).all()

    points: list[VectorEventPoint] = []
    for event in events:
        text = build_event_text(event)
        vector = deterministic_embedding(text, dim)
        points.append(VectorEventPoint(event_id=event.id, vector=vector, payload=_event_to_payload(event)))

    vector_store.upsert_events(points)
    return {"indexed": len(points)}
