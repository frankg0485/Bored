from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from flask import current_app

from backend.db.models import Event, UserProfile
from backend.extensions import db
from backend.services.embedding_service import InterestProfile, deterministic_embedding, extract_interest_profile
from backend.services.vector_store import VectorMatch, VectorStore


@dataclass
class PlanRequest:
    user_id: str
    text: str | None = None
    tags: list[str] | None = None
    k: int | None = None
    candidate_k: int | None = None
    days_ahead: int | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    exclude_event_ids: list[int] | None = None


class PlanService:
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store

    def update_user_profile(
        self,
        user_id: str,
        text: str | None,
        tags: list[str] | None,
        saved_event_ids: list[int] | None = None,
        ignored_event_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            db.session.add(profile)

        interest = extract_interest_profile(
            text or profile.raw_text,
            tags or profile.tags,
            enable_gemini=bool(current_app.config.get("ENABLE_GEMINI", False)),
        )

        profile.raw_text = text if text is not None else profile.raw_text
        profile.cleaned_text = interest.cleaned_text
        profile.tags = interest.tags

        merged_saved = set(profile.saved_event_ids or [])
        merged_ignored = set(profile.ignored_event_ids or [])

        if saved_event_ids:
            merged_saved.update(saved_event_ids)
        if ignored_event_ids:
            merged_ignored.update(ignored_event_ids)

        profile.saved_event_ids = sorted(merged_saved)
        profile.ignored_event_ids = sorted(merged_ignored)

        profile.embedding = self._embed_interest(interest)
        db.session.commit()

        return {
            "user_id": profile.user_id,
            "tags": profile.tags,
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
                tags=profile_interest.tags,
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
            profile.tags = profile_interest.tags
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
            "budget_min": request.budget_min,
            "budget_max": request.budget_max,
            "exclude_event_ids": sorted(exclude_ids),
        }

        has_tag_preferences = bool(profile_interest.tags)

        strict_filters = dict(base_filters)
        if has_tag_preferences:
            strict_filters["tags_any"] = profile_interest.tags

        strict_matches = self.vector_store.search(user_vector, top_k=candidate_k, filters=strict_filters)
        strict_filtered = self._post_filter(
            strict_matches,
            profile_interest.tags,
            request,
            exclude_ids,
            now_utc,
            require_tag_overlap=has_tag_preferences,
        )

        selected = self._rerank_with_diversity(strict_filtered, profile_interest.tags, now_utc, k)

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
                profile_interest.tags,
                request,
                relaxed_exclude_ids,
                now_utc,
                require_tag_overlap=False,
            )
            needed = k - len(selected)
            selected.extend(
                self._rerank_with_diversity(
                    relaxed_filtered,
                    profile_interest.tags,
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
                    "why": self._build_why(event, profile_interest.tags, request, now_utc),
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

        return extract_interest_profile(
            base_text,
            base_tags,
            enable_gemini=bool(current_app.config.get("ENABLE_GEMINI", False)),
        )

    def _resolve_user_vector(self, profile: UserProfile | None, interest: InterestProfile) -> list[float]:
        if profile and profile.embedding and interest.cleaned_text == (profile.cleaned_text or "") and interest.tags == (
            profile.tags or []
        ):
            return list(profile.embedding)

        vector = self._embed_interest(interest)
        if profile:
            profile.embedding = vector
        return vector

    def _embed_interest(self, interest: InterestProfile) -> list[float]:
        dim = int(current_app.config["EMBEDDING_DIM"])
        text = f"{interest.cleaned_text}\n{' '.join(interest.tags)}"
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

            event_start = _as_aware(event.start_time)
            if event_start < now_utc:
                continue

            if end_time and event_start > end_time:
                continue

            if request.budget_min is not None and event.price_max is not None and event.price_max < request.budget_min:
                continue

            if request.budget_max is not None and event.price_min is not None and event.price_min > request.budget_max:
                continue

            if require_tag_overlap and required:
                if not set(event.tags or []).intersection(required):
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

                event_tags = [tag.lower() for tag in event.tags or []]
                overlap_penalty = 0.0
                for tag in event_tags:
                    repeats = tag_counts.get(tag, 0)
                    if repeats >= 2:
                        overlap_penalty += 0.03 * (repeats - 1)

                soon_boost = 0.0
                start_time = _as_aware(event.start_time)
                if start_time <= now_utc + soon_delta:
                    soon_boost = 0.05

                tag_bonus = 0.01 if set(event_tags).intersection(set(user_tags)) else 0.0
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
                for tag in best_event.tags or []:
                    lowered = tag.lower()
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
        overlap = sorted(set(user_tags).intersection(set(event.tags or [])))
        if overlap:
            reasons.append(f"matches tags: {', '.join(overlap[:3])}")

        event_start = _as_aware(event.start_time)
        if event_start <= now_utc + timedelta(hours=float(current_app.config["SOON_BOOST_HOURS"])):
            reasons.append("happening soon")

        if request.budget_max is not None:
            if event.price_min is None or event.price_min <= request.budget_max:
                reasons.append("within budget")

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
        "start_time": event.start_time.isoformat() if event.start_time else None,
        "end_time": event.end_time.isoformat() if event.end_time else None,
        "venue_name": event.venue_name,
        "address": event.address,
        "city": event.city,
        "state": event.state,
        "country": event.country,
        "postal_code": event.postal_code,
        "lat": event.lat,
        "lng": event.lng,
        "price_min": event.price_min,
        "price_max": event.price_max,
        "currency": event.currency,
        "category": event.category,
        "tags": event.tags or [],
    }


def get_plan_service() -> PlanService:
    vector_store: VectorStore = current_app.extensions["vector_store"]
    return PlanService(vector_store=vector_store)
