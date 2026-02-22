from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
import os
from typing import Any

from flask import current_app

from backend.db.models import Event, UserProfile
from backend.extensions import db
from backend.services.embedding_service import InterestProfile, deterministic_embedding, extract_interest_profile, gemini_embedding
from backend.services.vector_store import VectorMatch, VectorStore

EARTH_RADIUS_KM = 6371.0


def _load_categories() -> list[str]:
    """Load categories from CSV file"""
    categories_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "api", "categories.csv")
    categories = []
    try:
        with open(categories_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if 'Category Name' in row:
                    categories.append(row['Category Name'])
    except Exception as e:
        print(f"Warning: Failed to load categories from {categories_path}: {e}")
        categories = ["General Entertainment"]  # Fallback
    return categories


def _parse_start_local(start_local: str) -> datetime:
    """Parse start_local string to datetime with UTC timezone"""
    try:
        dt = datetime.fromisoformat(start_local)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, AttributeError):
        # Fallback to current time if parsing fails
        return datetime.now(timezone.utc)


def _is_currently_open(opening_hours: dict | None, now: datetime | None = None) -> bool | None:
    """
    Check if a place is currently open based on its weekly opening_hours schedule.

    Returns:
        True  – currently open
        False – currently closed
        None  – no hours data (treat as always-open)
    """
    if not opening_hours:
        return None

    periods = opening_hours.get("periods")
    if not periods:
        return None

    if now is None:
        now = datetime.now()

    # Google day format: 0=Sunday, 1=Monday, ..., 6=Saturday
    python_weekday = now.weekday()  # 0=Mon, 6=Sun
    google_day = (python_weekday + 1) % 7

    current_minutes = now.hour * 60 + now.minute

    for p in periods:
        o = p.get("open")
        if not o:
            continue

        open_day = o.get("day", 0)
        open_min = o.get("hour", 0) * 60 + o.get("minute", 0)

        c = p.get("close")
        if c is None:
            # 24-hour period
            if open_day == google_day:
                return True
            continue

        close_day = c.get("day", 0)
        close_min = c.get("hour", 0) * 60 + c.get("minute", 0)

        # Same-day period
        if open_day == close_day == google_day:
            if open_min <= current_minutes <= close_min:
                return True
        # Spans midnight: open today, close tomorrow
        elif open_day == google_day and close_day == (google_day + 1) % 7:
            if current_minutes >= open_min:
                return True
        # We are in the "after-midnight" portion of yesterday's period
        elif close_day == google_day and open_day == (google_day - 1) % 7:
            if current_minutes <= close_min:
                return True

    return False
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


@dataclass
class PlanRequest:
    user_id: str
    text: str | None = None
    tags: list[str] | None = None
    k: int | None = None
    lat: float | None = None
    lng: float | None = None
    radius_km: float | None = None
    candidate_k: int | None = None
    days_ahead: int | None = None
    exclude_event_ids: list[int] | None = None


class PlanService:
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store

    def update_user_profile(
        self,
        user_id: str,
        saved_event_ids: list[int] | None = None,
        ignored_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """
        Update a user's saved and ignored event lists.
        Text-based queries should use plan() or recommend() endpoints.
        """
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            db.session.add(profile)

        merged_saved = set(profile.saved_event_ids or [])
        merged_ignored = set(profile.ignored_event_ids or [])

        if saved_event_ids:
            merged_saved.update(saved_event_ids)
        if ignored_event_ids:
            merged_ignored.update(ignored_event_ids)

        profile.saved_event_ids = sorted(merged_saved)
        profile.ignored_event_ids = sorted(merged_ignored)

        db.session.commit()

        return {
            "user_id": profile.user_id,
            "saved_event_ids": profile.saved_event_ids,
            "ignored_event_ids": profile.ignored_event_ids,
        }

    def plan(self, request: PlanRequest, now: datetime | None = None) -> dict[str, Any]:
        """
        Plan events for a user using text and/or tags for category-based matching.

        Combines user-provided text and tags to extract categories and generate a
        64-dim category embedding for semantic search.
        """
        if not request.user_id:
            raise ValueError("user_id is required")

        now_utc = now or datetime.now(timezone.utc)
        profile = db.session.query(UserProfile).filter_by(user_id=request.user_id).one_or_none()

        # Extract categories from text and tags
        available_categories = _load_categories()
        api_key = current_app.config.get("GEMINI_API_KEY")
        model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
        embedding_model = current_app.config.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        embedding_dim = int(current_app.config.get("EMBEDDING_DIM", 64))

        # Extract categories using Gemini if text is provided, or use tags directly
        if request.text or request.tags:
            interest = extract_interest_profile(
                text=request.text,
                explicit_categories=request.tags,
                available_categories=available_categories,
                api_key=api_key,
                model=model,
            )
            search_categories = interest.categories
        else:
            search_categories = []

        print(search_categories)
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

        # Create or update profile if needed
        if profile is None:
            profile = UserProfile(
                user_id=request.user_id,
                saved_event_ids=[],
                ignored_event_ids=[],
            )
            db.session.add(profile)
            db.session.commit()

        k = request.k or int(current_app.config["DEFAULT_PLAN_K"])
        candidate_k = request.candidate_k or int(current_app.config["DEFAULT_CANDIDATE_K"])

        exclude_ids = set(request.exclude_event_ids or [])
        exclude_ids.update(profile.ignored_event_ids or [])

        start_epoch = int(now_utc.timestamp())
        end_epoch = None
        if request.days_ahead is not None:
            end_epoch = int((now_utc + timedelta(days=request.days_ahead)).timestamp())

        base_filters = {
            "start_time_epoch_gte": start_epoch,
            "start_time_epoch_lte": end_epoch,
            "exclude_event_ids": sorted(exclude_ids),
        }

        # Optionally filter by categories
        has_tag_preferences = bool(search_categories)

        strict_filters = dict(base_filters)
        if has_tag_preferences:
            strict_filters["tags_any"] = search_categories

        # Search with category vector
        strict_matches = self.vector_store.search(
            user_vector,
            top_k=candidate_k,
            filters=strict_filters,
        )
        print(f"len strict matches:", len(strict_matches))

        strict_filtered = self._post_filter(
            strict_matches,
            search_categories,
            request,
            exclude_ids,
            now_utc,
            require_tag_overlap=has_tag_preferences,
        )
        print("len strict filtered", len(strict_filtered))
        selected = self._rerank_with_diversity(strict_filtered, search_categories, now_utc, k)

        # Relaxed search if we don't have enough results
        if has_tag_preferences and len(selected) < k:
            selected_ids = {match.event_id for match, _score in selected}
            relaxed_exclude_ids = set(exclude_ids).union(selected_ids)
            relaxed_filters = dict(base_filters)
            relaxed_filters["exclude_event_ids"] = sorted(relaxed_exclude_ids)

            relaxed_matches = self.vector_store.search(
                user_vector,
                top_k=candidate_k,
                filters=relaxed_filters,
            )
            relaxed_filtered = self._post_filter(
                relaxed_matches,
                search_categories,
                request,
                relaxed_exclude_ids,
                now_utc,
                require_tag_overlap=False,
            )
            needed = k - len(selected)
            selected.extend(
                self._rerank_with_diversity(
                    relaxed_filtered,
                    search_categories,
                    now_utc,
                    needed,
                )
            )

        selected = selected[:k]

        # Apply location filtering if user provided location
        if request.lat is not None and request.lng is not None:
            radius_km = request.radius_km if request.radius_km is not None else 50.0
            location_filtered = []
            for match, final_score in selected:
                event = db.session.get(Event, match.event_id)
                if event and event.lat is not None and event.lng is not None:
                    distance = haversine_km(request.lat, request.lng, event.lat, event.lng)
                    if distance <= radius_km:
                        location_filtered.append((match, final_score))
            selected = location_filtered

        event_ids = [item[0].event_id for item in selected]
        events = db.session.query(Event).filter(Event.id.in_(event_ids)).all() if event_ids else []
        event_by_id = {event.id: event for event in events}

        results = []
        for match, final_score in selected:
            event = event_by_id.get(match.event_id)
            if not event:
                continue

            # Calculate distance if user location was provided
            distance_km = None
            if request.lat is not None and request.lng is not None and event.lat is not None and event.lng is not None:
                distance_km = round(haversine_km(request.lat, request.lng, event.lat, event.lng), 1)

            results.append(
                {
                    "event_id": event.id,
                    "score": round(final_score, 6),
                    "distance_km": distance_km,
                    "why": self._build_why(event, search_categories, request, now_utc),
                    "event": serialize_event(event),
                }
            )

        return {
            "user_id": request.user_id,
            "k": k,
            "candidate_k": candidate_k,
            "search_tags": search_categories,
            "results": results,
        }

    def _post_filter(
        self,
        matches: list[VectorMatch],
        required_tags: list[str],
        request: PlanRequest,
        exclude_ids: set[int],
        now_utc: datetime,
        require_tag_overlap: bool = True,
    ) -> list[VectorMatch]:
        required = set(required_tags)
        end_time = now_utc + timedelta(days=request.days_ahead) if request.days_ahead is not None else None

        # Batch-load all candidate events in one query
        candidate_ids = [m.event_id for m in matches if m.event_id not in exclude_ids]
        if not candidate_ids:
            return []
        events = db.session.query(Event).filter(Event.id.in_(candidate_ids)).all()
        event_map = {e.id: e for e in events}

        deduped: dict[int, VectorMatch] = {}
        for match in matches:
            if match.event_id in exclude_ids:
                continue

            event = event_map.get(match.event_id)
            if event is None:
                continue

            event_start = _parse_start_local(event.start_local)
            if event_start < now_utc:
                continue

            if end_time and event_start > end_time:
                continue

            if require_tag_overlap and required:
                if not set(event.categories or []).intersection(required):
                    continue

            previous = deduped.get(match.event_id)
            if previous is None or match.score > previous.score:
                deduped[match.event_id] = match

        ordered = list(deduped.values())
        ordered.sort(key=lambda item: (-item.score, item.event_id))
        return ordered

    def _rerank_with_diversity(
        self,
        candidates: list[VectorMatch],
        user_tags: list[str],
        now_utc: datetime,
        k: int,
    ) -> list[tuple[VectorMatch, float]]:
        # Batch-load all candidate events in one query
        candidate_ids = [m.event_id for m in candidates]
        if not candidate_ids:
            return []
        events = db.session.query(Event).filter(Event.id.in_(candidate_ids)).all()
        event_map = {e.id: e for e in events}

        remaining = list(candidates)
        selected: list[tuple[VectorMatch, float]] = []
        tag_counts: dict[str, int] = {}

        soon_hours = float(current_app.config["SOON_BOOST_HOURS"])
        soon_delta = timedelta(hours=soon_hours)

        while remaining and len(selected) < k:
            best_idx = -1
            best_score = float("-inf")
            for idx, match in enumerate(remaining):
                event = event_map.get(match.event_id)
                if event is None:
                    continue

                event_categories = [cat.lower() for cat in event.categories or []]
                overlap_penalty = 0.0
                for cat in event_categories:
                    repeats = tag_counts.get(cat, 0)
                    if repeats >= 2:
                        overlap_penalty += 0.03 * (repeats - 1)

                soon_boost = 0.0
                start_time = _parse_start_local(event.start_local)
                if start_time <= now_utc + soon_delta:
                    soon_boost = 0.05

                tag_bonus = 0.01 if set(event_categories).intersection(set(user_tags)) else 0.0

                # Penalise places that are currently closed
                closed_penalty = 0.0
                open_status = _is_currently_open(event.opening_hours, now_utc.replace(tzinfo=None))
                if open_status is False:
                    closed_penalty = 0.15

                adjusted = match.score + soon_boost + tag_bonus - overlap_penalty - closed_penalty

                if adjusted > best_score:
                    best_score = adjusted
                    best_idx = idx
                elif adjusted == best_score and best_idx >= 0:
                    if match.event_id < remaining[best_idx].event_id:
                        best_idx = idx

            if best_idx < 0:
                break

            best_match = remaining.pop(best_idx)
            selected.append((best_match, best_score))

            best_event = event_map.get(best_match.event_id)
            if best_event:
                for cat in best_event.categories or []:
                    lowered = cat.lower()
                    tag_counts[lowered] = tag_counts.get(lowered, 0) + 1

        return selected

    def _build_why(
        self,
        event: Event,
        user_tags: list[str],
        request: PlanRequest,
        now_utc: datetime,
    ) -> list[str]:
        reasons: list[str] = []

        # Check for category overlap
        overlap = sorted(set(user_tags).intersection(set(event.categories or [])))
        if overlap:
            reasons.append(f"matches categories: {', '.join(overlap[:3])}")

        event_start = _parse_start_local(event.start_local)
        if event_start <= now_utc + timedelta(hours=float(current_app.config["SOON_BOOST_HOURS"])):
            reasons.append("happening soon")

        if not reasons:
            reasons.append("high semantic match")

        return reasons


def _as_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def serialize_event(event: Event) -> dict[str, Any]:
    open_status = _is_currently_open(event.opening_hours)
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "start_local": event.start_local,
        "end_local": event.end_local,
        "lat": event.lat,
        "lng": event.lng,
        "categories": event.categories or [],
        "opening_hours": event.opening_hours,
        "is_open": open_status,  # True / False / None (no data)
    }


def get_plan_service() -> PlanService:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    return PlanService(vector_store=vector_store)
