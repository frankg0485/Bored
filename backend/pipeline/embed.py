from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from backend.db.models import Event
from backend.extensions import db
from backend.services.embedding_service import build_event_embedding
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


def build_event_index(event_ids: list[int] | None = None, batch_size: int | None = None) -> dict[str, int]:
    """Build or update vector index for events using category-based embeddings with batching"""
    from backend.services.embedding_service import gemini_embedding, deterministic_embedding

    vector_store: VectorStore = current_app.extensions["vector_store"]
    dim = int(current_app.config["EMBEDDING_DIM"])
    batch_size = batch_size or int(current_app.config.get("EMBEDDING_BATCH_SIZE", 100))
    api_key = current_app.config.get("GEMINI_API_KEY")
    embedding_model = current_app.config.get("GEMINI_EMBEDDING_MODEL", "text-embedding-004")

    query = db.session.query(Event)
    if event_ids:
        query = query.filter(Event.id.in_(event_ids))

    events = query.order_by(Event.id.asc()).all()

    if not events:
        return {"indexed": 0}

    points: list[VectorEventPoint] = []

    # Process events in batches for better performance
    for i in range(0, len(events), batch_size):
        batch = events[i:i + batch_size]

        if api_key:
            try:
                # Prepare batch texts from categories
                batch_texts = []
                for event in batch:
                    categories = event.categories or []
                    text = " ".join(categories) if categories else "general event"
                    batch_texts.append(text)

                # Get batch embeddings from Gemini
                batch_embeddings = gemini_embedding(
                    text=batch_texts,
                    api_key=api_key,
                    model=embedding_model,
                    dim=dim
                )

                # Create points with batch embeddings
                for event, vector in zip(batch, batch_embeddings):
                    points.append(VectorEventPoint(
                        event_id=event.id,
                        vector=vector,
                        payload=_event_to_payload(event)
                    ))

                print(f"Embedded batch {i//batch_size + 1}/{(len(events) + batch_size - 1)//batch_size} ({len(batch)} events)")

            except Exception as e:
                print(f"Warning: Gemini batch embedding failed, using fallback: {e}")
                # Fallback to deterministic for this batch
                for event in batch:
                    categories = event.categories or []
                    text = " ".join(categories) if categories else "general event"
                    vector = deterministic_embedding(text, dim)
                    points.append(VectorEventPoint(
                        event_id=event.id,
                        vector=vector,
                        payload=_event_to_payload(event)
                    ))
        else:
            # No API key, use deterministic for entire batch
            for event in batch:
                categories = event.categories or []
                text = " ".join(categories) if categories else "general event"
                vector = deterministic_embedding(text, dim)
                points.append(VectorEventPoint(
                    event_id=event.id,
                    vector=vector,
                    payload=_event_to_payload(event)
                ))

    vector_store.upsert_events(points)
    return {"indexed": len(points)}
