from __future__ import annotations

import math

from flask import Blueprint, current_app, jsonify, request

from backend.db.models import Event
from backend.extensions import db
from backend.services.plan_service import serialize_event
from backend.services.vector_service import DIM, get_vector_service

search_bp = Blueprint("search", __name__)


@search_bp.post("/search")
def search_by_text():
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    k = int(payload.get("k", 5))

    if not text:
        return jsonify({"error": "text is required"}), 400

    api_key = current_app.config.get("GEMINI_API_KEY")
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash-exp")
    vs = get_vector_service()

    # Classify text → canonical vibes (same logic as categorize_activity.py)
    vibes: list[str] = []
    if api_key:
        try:
            from backend.services.embedding_service import classify_text_to_vibes
            vibes = classify_text_to_vibes(text, api_key, model)
        except Exception as e:
            current_app.logger.warning("Gemini vibe classification failed: %s", e)

    # Build query vector; fall back to uniform when no vibes were resolved
    if vibes:
        query_vector = vs.event_vector(vibes)
    else:
        query_vector = [1.0 / math.sqrt(DIM)] * DIM

    vector_store = current_app.extensions["vector_store"]
    # No time filter — venue-style results (Google Places) don't have meaningful
    # future start times, and we want to surface them regardless.
    matches = vector_store.search(query_vector, top_k=k, filters=None)

    event_ids = [m.event_id for m in matches]
    events = (
        db.session.query(Event).filter(Event.id.in_(event_ids)).all()
        if event_ids
        else []
    )
    event_by_id = {e.id: e for e in events}

    results = []
    for match in matches:
        event = event_by_id.get(match.event_id)
        if event:
            results.append(
                {
                    "event_id": event.id,
                    "score": round(match.score, 6),
                    "event": serialize_event(event),
                }
            )

    return jsonify({"text": text, "vibes": vibes, "k": k, "results": results}), 200
