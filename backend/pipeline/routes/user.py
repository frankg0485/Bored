from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.plan_service import get_plan_service


user_bp = Blueprint("user", __name__, url_prefix="/user")


@user_bp.post("/interests")
def user_interests() -> tuple:
    payload = request.get_json(silent=True) or {}
    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("'user_id' is required")

    text = payload.get("text")
    tags = payload.get("tags") or []
    vibe_weights = payload.get("vibe_weights")  # e.g. {"Nightlife": 0.9, "Food & Drink": 0.4}
    saved_event_ids = payload.get("saved_event_ids") or []
    ignored_event_ids = payload.get("ignored_event_ids") or []

    if vibe_weights is not None and not isinstance(vibe_weights, dict):
        raise ValueError("'vibe_weights' must be a JSON object mapping vibe names to numeric weights")

    service = get_plan_service()
    profile = service.update_user_profile(
        user_id=user_id,
        text=text,
        tags=tags,
        vibe_weights=vibe_weights,
        saved_event_ids=saved_event_ids,
        ignored_event_ids=ignored_event_ids,
    )

    return jsonify(profile), 200
