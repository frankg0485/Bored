from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from typing import Any

from flask import current_app

from backend.db.models import Event, UserProfile
from backend.extensions import db
from backend.services.embedding_service import InterestProfile, deterministic_embedding, extract_interest_profile
from backend.services.vector_service import get_vector_service
from backend.services.vector_store import VectorMatch, VectorStore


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


@dataclass
class PlanRequest:
    user_id: str
    text: str | None = None
    tags: list[str] | None = None
    k: int | None = None
    candidate_k: int | None = None
    days_ahead: int | None = None
    exclude_event_ids: list[int] | None = None


class PlanService:
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store

    def update_user_profile(
        self,
        user_id: str,
        text: str | None,
        tags: list[str] | None,
        vibe_weights: dict[str, float] | None = None,
        saved_event_ids: list[int] | None = None,
        ignored_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            db.session.add(profile)

        available_categories = _load_categories()
        api_key = current_app.config.get("GEMINI_API_KEY")
        model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash-exp")

        interest = extract_interest_profile(
            text=text or profile.raw_text,
            explicit_categories=tags or profile.tags,
            available_categories=available_categories,
            api_key=api_key,
            model=model,
        )

        profile.raw_text = text if text is not None else profile.raw_text
        profile.cleaned_text = interest.cleaned_text
        profile.tags = interest.categories

        # Merge vibe_weights: incoming values overwrite existing ones per vibe
        if vibe_weights is not None:
            merged_weights = dict(profile.vibe_weights or {})
            merged_weights.update({k: float(v) for k, v in vibe_weights.items()})
            profile.vibe_weights = merged_weights

        merged_saved = set(profile.saved_event_ids or [])
        merged_ignored = set(profile.ignored_event_ids or [])

        if saved_event_ids:
            merged_saved.update(saved_event_ids)
        if ignored_event_ids:
            merged_ignored.update(ignored_event_ids)

        profile.saved_event_ids = sorted(merged_saved)
        profile.ignored_event_ids = sorted(merged_ignored)

        # Build embedding: prefer vibe_weights when available, fall back to tag-based SHA256
        profile.embedding = self._build_embedding(profile.vibe_weights, interest)
        db.session.commit()

        vs = get_vector_service()
        return {
            "user_id": profile.user_id,
            "categories": profile.tags,
            "vibe_weights": profile.vibe_weights or {},
            "top_vibes": vs.top_vibes(profile.embedding, n=3) if profile.embedding else [],
            "saved_event_ids": profile.saved_event_ids,
            "ignored_event_ids": profile.ignored_event_ids,
        }

    def plan(self, request: PlanRequest, now: datetime | None = None) -> dict[str, Any]:
        if not request.user_id:
            raise ValueError("user_id is required")

        now_utc = now or datetime.now(timezone.utc)

        profile = db.session.query(UserProfile).filter_by(user_id=request.user_id).one_or_none()
        profile_interest = self._resolve_interest_profile(request, profile)
        user_vector = self._resolve_user_vector(profile, profile_interest)

        if profile is None:
            profile = UserProfile(
                user_id=request.user_id,
                raw_text=request.text,
                cleaned_text=profile_interest.cleaned_text,
                tags=profile_interest.categories,
                embedding=user_vector,
                saved_event_ids=[],
                ignored_event_ids=[],
            )
            db.session.add(profile)
            db.session.commit()
        elif request.text is not None or request.tags is not None:
            # Keep profile in sync when /plan receives fresher interests.
            profile.raw_text = request.text if request.text is not None else profile.raw_text
            profile.cleaned_text = profile_interest.cleaned_text
            profile.tags = profile_interest.categories
            profile.embedding = user_vector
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

        has_tag_preferences = bool(profile_interest.categories)

        strict_filters = dict(base_filters)
        if has_tag_preferences:
            strict_filters["tags_any"] = profile_interest.categories

        strict_matches = self.vector_store.search(user_vector, top_k=candidate_k, filters=strict_filters)
        print("len strict matches:", len(strict_matches))
        strict_filtered = self._post_filter(
            strict_matches,
            profile_interest.categories,
            request,
            exclude_ids,
            now_utc,
            require_tag_overlap=has_tag_preferences,
        )
        print("len strict filtered", len(strict_filtered))
        selected = self._rerank_with_diversity(strict_filtered, profile_interest.categories, now_utc, k)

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
                profile_interest.categories,
                request,
                relaxed_exclude_ids,
                now_utc,
                require_tag_overlap=False,
            )
            needed = k - len(selected)
            selected.extend(
                self._rerank_with_diversity(
                    relaxed_filtered,
                    profile_interest.categories,
                    now_utc,
                    needed,
                )
            )

        selected = selected[:k]

        event_ids = [item[0].event_id for item in selected]
        events = db.session.query(Event).filter(Event.id.in_(event_ids)).all() if event_ids else []
        event_by_id = {event.id: event for event in events}

        results = []
        for match, final_score in selected:
            event = event_by_id.get(match.event_id)
            if not event:
                continue
            results.append(
                {
                    "event_id": event.id,
                    "score": round(final_score, 6),
                    "why": self._build_why(event, profile_interest.categories, request, now_utc),
                    "event": serialize_event(event),
                }
            )

        return {
            "user_id": request.user_id,
            "k": k,
            "candidate_k": candidate_k,
            "results": results,
        }

    def _resolve_interest_profile(self, request: PlanRequest, profile: UserProfile | None) -> InterestProfile:
        base_text = request.text
        if base_text is None and profile is not None:
            base_text = profile.raw_text

        base_tags = request.tags
        if base_tags is None and profile is not None:
            base_tags = profile.tags

        available_categories = _load_categories()
        api_key = current_app.config.get("GEMINI_API_KEY")
        model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash-exp")

        return extract_interest_profile(
            text=base_text,
            explicit_categories=base_tags,
            available_categories=available_categories,
            api_key=api_key,
            model=model,
        )

    def _resolve_user_vector(self, profile: UserProfile | None, interest: InterestProfile) -> list[float]:
        """Return the user's current embedding, recomputing only when the profile has changed."""
        # If the profile has vibe_weights, those are always authoritative
        if profile and profile.vibe_weights and profile.embedding:
            return list(profile.embedding)

        # Legacy path: interest text / categories haven't changed → reuse cached embedding
        if (
            profile
            and profile.embedding
            and interest.cleaned_text == (profile.cleaned_text or "")
            and interest.categories == (profile.tags or [])
        ):
            return list(profile.embedding)

        vector = self._build_embedding(profile.vibe_weights if profile else None, interest)
        if profile:
            profile.embedding = vector
        return vector

    def _build_embedding(
        self,
        vibe_weights: dict[str, float] | None,
        interest: InterestProfile,
    ) -> list[float]:
        """
        Build the user's preference vector.

        Priority:
          1. vibe_weights (set via /user/interests) → 11-dim VectorService
          2. Gemini text embedding of interest categories (uses EMBEDDING_DIM)
          3. Deterministic SHA256 fallback (no API key available)
        """
        if vibe_weights:
            return get_vector_service().user_vector(vibe_weights)

        # Fallback for users who haven't set vibe_weights: produce a consistent
        # 11-dim hash vector so it lives in the same space as event vibe vectors.
        # Gemini text embeddings cannot be used here because an arbitrary 11-dim
        # Gemini output is not aligned to the vibe dimension axes.
        dim = int(current_app.config["EMBEDDING_DIM"])
        text = f"{interest.cleaned_text}\n{' '.join(interest.categories)}"
        return deterministic_embedding(text, dim)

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

        deduped: dict[int, VectorMatch] = {}
        for match in matches:
            if match.event_id in exclude_ids:
                continue

            event = db.session.get(Event, match.event_id)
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
        remaining = list(candidates)
        selected: list[tuple[VectorMatch, float]] = []
        tag_counts: dict[str, int] = {}

        soon_hours = float(current_app.config["SOON_BOOST_HOURS"])
        soon_delta = timedelta(hours=soon_hours)

        while remaining and len(selected) < k:
            best_idx = -1
            best_score = float("-inf")
            for idx, match in enumerate(remaining):
                event = db.session.get(Event, match.event_id)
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
                adjusted = match.score + soon_boost + tag_bonus - overlap_penalty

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

            best_event = db.session.get(Event, best_match.event_id)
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

        # Prefer vibe-level explanation when the event has been categorised
        if event.vibes:
            reasons.append(f"vibe match: {', '.join(event.vibes[:3])}")
        else:
            # Legacy: tag/category overlap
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
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "start_local": event.start_local,
        "end_local": event.end_local,
        "lat": event.lat,
        "lng": event.lng,
        "categories": event.categories or [],
        "vibes": event.vibes or [],
        "parent_category": event.parent_category,
    }


def get_plan_service() -> PlanService:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    return PlanService(vector_store=vector_store)
