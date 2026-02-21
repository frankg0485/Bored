from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app

from backend.db.models import Event
from backend.extensions import db
from backend.services.embedding_service import gemini_embedding, deterministic_embedding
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


def build_event_index(event_ids: list[int] | None = None, batch_size: int | None = None) -> dict[str, int]:
    """
    Build or rebuild the vector index for events.

    Each event gets TWO embeddings:
    1. Vibe vector (11-dim): Derived from event.vibes for fuzzy search
    2. Category vector (64-dim): Gemini embedding of event.categories for specific search
    """
    vector_store: VectorStore = current_app.extensions["vector_store"]
    vs = get_vector_service()

    # Config
    api_key = current_app.config.get("GEMINI_API_KEY")
    category_model = current_app.config.get("GEMINI_CATEGORY_EMBEDDING_MODEL", "gemini-embedding-001")
    category_dim = int(current_app.config.get("CATEGORY_DIM", 64))
    batch_size = batch_size or int(current_app.config.get("EMBEDDING_BATCH_SIZE", 100))

    query = db.session.query(Event)
    if event_ids:
        query = query.filter(Event.id.in_(event_ids))

    events = query.order_by(Event.id.asc()).all()

    if not events:
        return {"indexed": 0}

    points: list[VectorEventPoint] = []

    # Process in batches for category embeddings
    for i in range(0, len(events), batch_size):
        batch = events[i:i + batch_size]

        # Generate vibe vectors (11-dim, from vibes field)
        vibe_vectors = [vs.event_vector(event.vibes or []) for event in batch]

        # Generate category vectors (64-dim, from categories field)
        if api_key:
            try:
                # Prepare category texts for batch embedding
                category_texts = [" ".join(event.categories or []) or "general" for event in batch]

                # Batch Gemini embedding for categories
                category_vectors = gemini_embedding(
                    text=category_texts,
                    api_key=api_key,
                    model=category_model,
                    dim=category_dim
                )

                print(f"Embedded batch {i//batch_size + 1}/{(len(events) + batch_size - 1)//batch_size} ({len(batch)} events)")
            except Exception as e:
                print(f"Warning: Gemini category embedding failed, using fallback: {e}")
                # Fallback to deterministic embeddings
                category_vectors = [
                    deterministic_embedding(" ".join(event.categories or []) or "general", category_dim)
                    for event in batch
                ]
        else:
            # No API key: use deterministic embeddings
            category_vectors = [
                deterministic_embedding(" ".join(event.categories or []) or "general", category_dim)
                for event in batch
            ]

        # Create points with both vectors
        for event, vibe_vec, category_vec in zip(batch, vibe_vectors, category_vectors):
            points.append(
                VectorEventPoint(
                    event_id=event.id,
                    vibe_vector=vibe_vec,
                    category_vector=category_vec,
                    payload=_event_to_payload(event),
                )
            )

    vector_store.upsert_events(points)
    return {"indexed": len(points)}
