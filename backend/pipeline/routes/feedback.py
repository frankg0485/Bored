from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.db.models import Event, Feedback, UserProfile
from backend.extensions import db
from backend.services.plan_service import get_plan_service
from backend.services.vector_service import get_vector_service

ALLOWED_ACTIONS = {"save", "like", "ignore"}
DEFAULT_VETO_ALPHA = 0.20

feedback_bp = Blueprint("feedback", __name__)


@feedback_bp.post("/feedback")
def feedback() -> tuple:
    payload = request.get_json(silent=True) or {}
    user_id = payload.get("user_id")
    event_id = payload.get("event_id")
    action = (payload.get("action") or "").lower()

    if not user_id:
        raise ValueError("'user_id' is required")
    if action not in ALLOWED_ACTIONS:
        raise ValueError(f"'action' must be one of: {sorted(ALLOWED_ACTIONS)}")

    row = Feedback(user_id=user_id, event_id=event_id, action=action)
    db.session.add(row)

    profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
    if profile is None:
        service = get_plan_service()
        service.update_user_profile(user_id=user_id, text=None, tags=[])
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one()

    if action in {"save", "like"} and event_id is not None:
        saved = set(profile.saved_event_ids or [])
        saved.add(int(event_id))
        profile.saved_event_ids = sorted(saved)

    if action == "ignore" and event_id is not None:
        ignored = set(profile.ignored_event_ids or [])
        ignored.add(int(event_id))
        profile.ignored_event_ids = sorted(ignored)

    db.session.commit()
    return jsonify({"status": "ok"}), 200


@feedback_bp.post("/feedback/veto")
def feedback_veto() -> tuple:
    """
    POST /feedback/veto

    Apply a veto penalty: nudge the user's vibe vector away from the
    vetoed event's vibes, then permanently exclude the event.

    Two things happen atomically:
      1. Vector update — each vibe the event shares with the user's
         profile gets its weight reduced by (alpha * current_weight).
         The embedding is recomputed from the updated weights.
      2. Exclusion  — the event is added to ignored_event_ids so it
         never surfaces again.

    Request body:
        user_id   (str, required)
        event_id  (int, required)
        alpha     (float, optional, default 0.20) — penalty strength in [0, 1]

    Response:
        {
          "status": "ok",
          "user_id": ...,
          "event_id": ...,
          "vibe_penalty": [...],   # which vibes were reduced
          "vibe_weights": {...},   # updated weights after penalty
          "top_vibes": [...]       # new top-3 vibes
        }
    """
    payload = request.get_json(silent=True) or {}

    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("'user_id' is required")

    event_id = payload.get("event_id")
    if event_id is None:
        raise ValueError("'event_id' is required")

    try:
        event_id = int(event_id)
    except (TypeError, ValueError):
        raise ValueError("'event_id' must be an integer")

    raw_alpha = payload.get("alpha", DEFAULT_VETO_ALPHA)
    try:
        alpha = float(raw_alpha)
    except (TypeError, ValueError):
        raise ValueError("'alpha' must be a number")
    if not 0.0 < alpha <= 1.0:
        raise ValueError("'alpha' must be in the range (0, 1]")

    # ── Load event ────────────────────────────────────────────────────────────
    event = db.session.get(Event, event_id)
    if event is None:
        raise ValueError(f"Event {event_id} not found")

    event_vibes: list[str] = event.vibes or []

    # ── Load / create user profile ────────────────────────────────────────────
    profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
    if profile is None:
        service = get_plan_service()
        service.update_user_profile(user_id=user_id, text=None, tags=[])
        profile = db.session.query(UserProfile).filter_by(user_id=user_id).one()

    vs = get_vector_service()

    # ── Apply veto penalty ────────────────────────────────────────────────────
    #
    # Strategy A — vibe_weights exist (normal path after onboarding):
    #   Reduce each vetoed vibe's weight by alpha * current_weight, then
    #   recompute the unit-vector embedding from the updated weights.
    #
    # Strategy B — only a raw embedding (legacy / zero-profile):
    #   Call veto_nudge() directly on the unit vector.
    #
    vibe_penalty: list[str] = []

    if profile.vibe_weights:
        weights = dict(profile.vibe_weights)
        for vibe in event_vibes:
            if vibe in weights and weights[vibe] > 0.0:
                weights[vibe] = max(0.0, weights[vibe] * (1.0 - alpha))
                vibe_penalty.append(vibe)
        profile.vibe_weights = weights
        profile.embedding = vs.user_vector(weights)
    else:
        # No vibe_weights yet — nudge the raw embedding
        user_vec = list(profile.embedding) if profile.embedding else vs.zero_vector()
        event_vec = vs.event_vector(event_vibes)
        new_vec = vs.veto_nudge(user_vec, event_vec, alpha=alpha)
        profile.embedding = new_vec
        vibe_penalty = [v for v in event_vibes if v]  # all vetoed vibes

    # ── Exclude event permanently ─────────────────────────────────────────────
    ignored = set(profile.ignored_event_ids or [])
    ignored.add(event_id)
    profile.ignored_event_ids = sorted(ignored)

    # ── Log feedback record ───────────────────────────────────────────────────
    db.session.add(Feedback(user_id=user_id, event_id=event_id, action="veto"))
    db.session.commit()

    top_vibes = vs.top_vibes(profile.embedding, n=3) if profile.embedding else []

    return jsonify({
        "status": "ok",
        "user_id": user_id,
        "event_id": event_id,
        "vibe_penalty": vibe_penalty,
        "vibe_weights": profile.vibe_weights or {},
        "top_vibes": top_vibes,
    }), 200
