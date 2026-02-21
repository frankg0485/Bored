"""
RecommendService — the "I'm Bored" single-decision engine.

Given a user_id (and optional lat/lng), returns exactly one event:
the highest vibe-match activity that is upcoming and within reach.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from flask import current_app

from backend.db.models import Event, UserProfile
from backend.extensions import db
from backend.services.plan_service import serialize_event
from backend.services.vector_service import VIBE_INDEX, get_vector_service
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
        mode: str,
        text: str | None = None,
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        exclude_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """
        Return the single best event for a user.

        Fuzzy mode: Uses user's stored vibe_weights (11-dim vibe vector)
        Specific mode: Extracts categories from text and generates category embedding (64-dim)

        Steps:
          1. Determine mode and generate appropriate query vector
          2. Search vector store for upcoming candidates (time-filtered).
          3. Post-filter by geo radius if lat/lng are given.
          4. Return the top-scored candidate as the "decision".
        """
        now_epoch = int(datetime.now(timezone.utc).timestamp())
        vs = get_vector_service()

        # ── 1. User vector and mode selection ─────────────────────────────────
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()

        if mode == "fuzzy":
            # Fuzzy mode: requires stored vibe_weights
            if not profile or not profile.vibe_weights:
                raise ValueError(
                    "Fuzzy mode requires vibe_weights. "
                    "Please set your vibe preferences via /user/interests first."
                )
            user_vector = vs.user_vector(profile.vibe_weights)
            vector_name = "vibe"
            top_vibes = vs.top_vibes(user_vector, n=3)

        elif mode == "specific":
            # Specific mode: requires text input
            if not text:
                raise ValueError("Specific mode requires 'text' input to extract categories.")

            # Extract categories from text
            from backend.services.embedding_service import (
                extract_interest_profile,
                gemini_embedding,
                deterministic_embedding,
            )
            from backend.services.plan_service import _load_categories

            available_categories = _load_categories()
            api_key = current_app.config.get("GEMINI_API_KEY")
            model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash-exp")
            category_model = current_app.config.get("GEMINI_CATEGORY_EMBEDDING_MODEL", "gemini-embedding-001")
            category_dim = int(current_app.config.get("CATEGORY_DIM", 64))

            interest = extract_interest_profile(
                text=text,
                explicit_categories=None,
                available_categories=available_categories,
                api_key=api_key,
                model=model,
            )

            # Generate category embedding
            category_text = " ".join(interest.categories) if interest.categories else "general"

            if api_key:
                try:
                    user_vector = gemini_embedding(
                        text=category_text,
                        api_key=api_key,
                        model=category_model,
                        dim=category_dim
                    )
                except Exception as e:
                    print(f"Warning: Gemini category embedding failed, using fallback: {e}")
                    user_vector = deterministic_embedding(category_text, category_dim)
            else:
                user_vector = deterministic_embedding(category_text, category_dim)

            vector_name = "category"
            top_vibes = []  # Not applicable for specific mode

        else:
            raise ValueError(f"Invalid mode: {mode}. Must be 'fuzzy' or 'specific'.")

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
            user_vector, top_k=candidate_k, filters=filters, vector_name=vector_name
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
                "mode": mode,
                "top_vibes": top_vibes,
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
                "mode": mode,
                "top_vibes": top_vibes,
                "location_filtered": location_filtered,
                "decision": None,
                "message": "No matching events found.",
            }

        # Which of the event's vibes does the user actually care about? (fuzzy mode only)
        vibe_match = []
        if mode == "fuzzy":
            vibe_match = [
                v for v in (event.vibes or [])
                if v in VIBE_INDEX and user_vector[VIBE_INDEX[v]] > 0.0
            ]

        # Distance to the event (only computed when the user provided location)
        distance_km: float | None = None
        if location_filtered and event.lat is not None and event.lng is not None:
            distance_km = round(haversine_km(lat, lng, event.lat, event.lng), 2)

        return {
            "user_id": user_id,
            "mode": mode,
            "top_vibes": top_vibes,
            "location_filtered": location_filtered,
            "decision": {
                "event_id": event.id,
                "score": round(best.score, 6),
                "distance_km": distance_km,
                "vibe_match": vibe_match,
                "event": serialize_event(event),
            },
        }


    def recommend_for_group(
        self,
        user_ids: list[str],
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        exclude_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """
        Return the single best event for a group.

        Steps:
          1. Load each user's embedding; build per-user metadata.
          2. Compute the group centroid (mean vector) — the mathematical
             compromise across all preferences.
          3. Union all per-user ignored lists into the exclusion set.
          4. Search + location-filter exactly like recommend(), but with
             the centroid vector instead of a single user's vector.
          5. Return one decision with group-level context.

        Users with no profile contribute a zero vector, which has no
        effect on the centroid other than diluting it slightly.
        """
        now_epoch = int(datetime.now(timezone.utc).timestamp())
        vs = get_vector_service()

        # ── 1. Load per-user data ─────────────────────────────────────────────
        vectors: list[list[float]] = []
        per_user_top_vibes: dict[str, list[str]] = {}
        excluded: set[int] = set(exclude_event_ids or [])

        for uid in user_ids:
            profile = (
                db.session.query(UserProfile).filter_by(user_id=uid).one_or_none()
            )
            if profile and profile.embedding:
                vec = list(profile.embedding)
                vectors.append(vec)
                per_user_top_vibes[uid] = vs.top_vibes(vec, n=3)
                excluded.update(profile.ignored_event_ids or [])
            else:
                # No profile → neutral contribution
                per_user_top_vibes[uid] = []

        # ── 2. Group centroid ─────────────────────────────────────────────────
        centroid = vs.group_centroid(vectors)   # zero vector if no profiles
        centroid_top_vibes = vs.top_vibes(centroid, n=3)

        # ── 3. Vector search ──────────────────────────────────────────────────
        candidate_k = int(current_app.config.get("DEFAULT_CANDIDATE_K", 200))
        filters = {
            "start_time_epoch_gte": now_epoch,
            "exclude_event_ids": sorted(excluded),
        }

        candidates = self.vector_store.search(
            centroid, top_k=candidate_k, filters=filters
        )

        # ── 4. Location filter ────────────────────────────────────────────────
        location_filtered = lat is not None and lng is not None
        if location_filtered:
            candidates = [
                c for c in candidates
                if _within_radius(c.payload, lat, lng, radius_km)
            ]

        # ── 5. No results ─────────────────────────────────────────────────────
        base = {
            "user_ids": user_ids,
            "centroid_top_vibes": centroid_top_vibes,
            "per_user_top_vibes": per_user_top_vibes,
            "location_filtered": location_filtered,
        }

        if not candidates:
            return {
                **base,
                "decision": None,
                "message": (
                    "No matching events found for the group. "
                    "Try expanding the radius or having members update their interests."
                ),
            }

        # ── 6. Best group match ───────────────────────────────────────────────
        best = candidates[0]
        event = db.session.get(Event, best.event_id)
        if event is None:
            return {**base, "decision": None, "message": "No matching events found."}

        # Vibes the centroid (group) actually cares about
        vibe_match = [
            v for v in (event.vibes or [])
            if v in VIBE_INDEX and centroid[VIBE_INDEX[v]] > 0.0
        ]

        distance_km: float | None = None
        if location_filtered and event.lat is not None and event.lng is not None:
            distance_km = round(haversine_km(lat, lng, event.lat, event.lng), 2)

        return {
            **base,
            "decision": {
                "event_id": event.id,
                "score": round(best.score, 6),
                "distance_km": distance_km,
                "vibe_match": vibe_match,
                "event": serialize_event(event),
            },
        }


# ── Factory ───────────────────────────────────────────────────────────────────

def get_recommend_service() -> RecommendService:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    return RecommendService(vector_store=vector_store)
