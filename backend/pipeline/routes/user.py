from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.plan_service import get_plan_service


user_bp = Blueprint("user", __name__, url_prefix="/user")


@user_bp.post("/interests")
def user_interests() -> tuple:
    """
    POST /user/interests

    Update a user's vibe preferences (fuzzy search profile).
    Does NOT accept text input - text-based queries should use /plan or /recommend.

    Request body:
        user_id (str, required)
        vibe_weights (dict, optional) - e.g. {"Nightlife": 0.9, "Food & Drink": 0.4}
        saved_event_ids (list[int], optional)
        ignored_event_ids (list[int], optional)
    """
    payload = request.get_json(silent=True) or {}
    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("'user_id' is required")

    vibe_weights = payload.get("vibe_weights")  # e.g. {"Nightlife": 0.9, "Food & Drink": 0.4}
    saved_event_ids = payload.get("saved_event_ids") or []
    ignored_event_ids = payload.get("ignored_event_ids") or []

    if vibe_weights is not None and not isinstance(vibe_weights, dict):
        raise ValueError("'vibe_weights' must be a JSON object mapping vibe names to numeric weights")

    service = get_plan_service()
    profile = service.update_user_profile(
        user_id=user_id,
        vibe_weights=vibe_weights,
        saved_event_ids=saved_event_ids,
        ignored_event_ids=ignored_event_ids,
    )

    return jsonify(profile), 200
