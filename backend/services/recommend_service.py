"""
RecommendService — the "I'm Bored" single-decision engine.

Given a user_id (and optional lat/lng), returns exactly one event:
the highest category-match activity that is upcoming and within reach.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from flask import current_app

from backend.db.models import Event, UserProfile
from backend.extensions import db
from backend.services.plan_service import serialize_event, _load_categories
from backend.services.embedding_service import extract_interest_profile, gemini_embedding, deterministic_embedding
from backend.services.vector_store import VectorStore

EARTH_RADIUS_KM = 6371.0
DEFAULT_RADIUS_KM = 50.0


# ── Geo helper ────────────────────────────────────────────────────────────────

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres between two (lat, lon) pairs."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _within_radius(payload: dict, lat: float, lng: float, radius_km: float) -> bool:
    """True if the event payload's location is within radius_km of (lat, lng)."""
    event_lat = payload.get("lat")
    event_lng = payload.get("lng")
    if event_lat is None or event_lng is None:
        # Events without coordinates are invisible when the user provides location.
        return False
    return haversine_km(lat, lng, event_lat, event_lng) <= radius_km


# ── Service ───────────────────────────────────────────────────────────────────

class RecommendService:
    def __init__(self, vector_store: VectorStore) -> None:
        self.vector_store = vector_store

    def recommend(
        self,
        user_id: str,
        text: str | None = None,
        tags: list[str] | None = None,
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        exclude_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """
        Return the single best event for a user.

        Uses text and/or tags to extract categories and generate a 64-dim category embedding.

        Steps:
          1. Extract categories from text/tags and generate query vector
          2. Search vector store for upcoming candidates (time-filtered).
          3. Post-filter by geo radius if lat/lng are given.
          4. Return the top-scored candidate as the "decision".
        """
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        # ── 1. User vector generation ─────────────────────────────────────────
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()

        # Extract categories from text and tags
        available_categories = _load_categories()
        api_key = current_app.config.get("GEMINI_API_KEY")
        model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
        embedding_model = current_app.config.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        embedding_dim = int(current_app.config.get("EMBEDDING_DIM", 64))

        # Extract categories using Gemini if text is provided, or use tags directly
        if text or tags:
            interest = extract_interest_profile(
                text=text,
                explicit_categories=tags,
                available_categories=available_categories,
                api_key=api_key,
                model=model,
            )
            search_categories = interest.categories
        else:
            search_categories = []

        # Generate category embedding
        category_text = " ".join(search_categories) if search_categories else "general"

        if api_key:
            try:
                user_vector = gemini_embedding(
                    text=category_text,
                    api_key=api_key,
                    model=embedding_model,
                    dim=embedding_dim
                )
            except Exception as e:
                print(f"Warning: Gemini embedding failed, using fallback: {e}")
                user_vector = deterministic_embedding(category_text, embedding_dim)
        else:
            user_vector = deterministic_embedding(category_text, embedding_dim)

        # ── 2. Exclusion set ──────────────────────────────────────────────────
        excluded: set[int] = set(exclude_event_ids or [])
        if profile:
            excluded.update(profile.ignored_event_ids or [])

        # ── 3. Vector search — upcoming events only ───────────────────────────
        candidate_k = int(current_app.config.get("DEFAULT_CANDIDATE_K", 200))
        filters = {
            "start_time_epoch_gte": now_epoch,
            "exclude_event_ids": sorted(excluded),
        }

        candidates = self.vector_store.search(
            user_vector, top_k=candidate_k, filters=filters
        )

        # ── 4. Location filter ────────────────────────────────────────────────
        location_filtered = lat is not None and lng is not None
        if location_filtered:
            candidates = [
                c for c in candidates
                if _within_radius(c.payload, lat, lng, radius_km)
            ]

        # ── 5. No results ─────────────────────────────────────────────────────
        if not candidates:
            return {
                "user_id": user_id,
                "location_filtered": location_filtered,
                "decision": None,
                "message": (
                    "No matching events found. "
                    "Try expanding your radius or updating your interests."
                ),
            }

        # ── 6. Best match ─────────────────────────────────────────────────────
        best = candidates[0]
        event = db.session.get(Event, best.event_id)
        if event is None:
            # Stale index entry — shouldn't normally happen
            return {
                "user_id": user_id,
                "location_filtered": location_filtered,
                "decision": None,
                "message": "No matching events found.",
            }

        # Distance to the event (only computed when the user provided location)
        distance_km: float | None = None
        if location_filtered and event.lat is not None and event.lng is not None:
            distance_km = round(haversine_km(lat, lng, event.lat, event.lng), 2)

        return {
            "user_id": user_id,
            "location_filtered": location_filtered,
            "decision": {
                "event_id": event.id,
                "score": round(best.score, 6),
                "distance_km": distance_km,
                "event": serialize_event(event),
            },
        }


# ── Factory ───────────────────────────────────────────────────────────────────

def get_recommend_service() -> RecommendService:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    return RecommendService(vector_store=vector_store)
