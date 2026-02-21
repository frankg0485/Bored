from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.plan_service import PlanRequest, get_plan_service


plan_bp = Blueprint("plan", __name__)


@plan_bp.post("/plan")
def plan() -> tuple:
    """
    POST /plan

    Plan a set of events for a user using either fuzzy or specific search.

    Request body:
        user_id (str, required)
        mode (str, required) - "fuzzy" or "specific"
        text (str, optional) - Required for specific mode, ignored for fuzzy mode
        tags (list[str], optional) - Additional category filters
        k (int, optional) - Number of results to return
        candidate_k (int, optional) - Number of candidates to consider
        days_ahead (int, optional) - Number of days to look ahead
        exclude_event_ids (list[int], optional) - Events to exclude

    Mode behavior:
        - "fuzzy": Uses user's vibe_weights for vibe-based matching (11-dim)
        - "specific": Uses text input to extract categories and generate category embedding (64-dim)
    """
    payload = request.get_json(silent=True) or {}

    mode = payload.get("mode")
    if not mode:
        raise ValueError("'mode' is required. Must be 'fuzzy' or 'specific'.")
    if mode not in {"fuzzy", "specific"}:
        raise ValueError("'mode' must be either 'fuzzy' or 'specific'.")

    request_obj = PlanRequest(
        user_id=payload.get("user_id", ""),
        mode=mode,
        text=payload.get("text"),
        tags=payload.get("tags"),
        k=payload.get("k"),
        candidate_k=payload.get("candidate_k"),
        days_ahead=payload.get("days_ahead"),
        exclude_event_ids=payload.get("exclude_event_ids"),
    )

    service = get_plan_service()
    result = service.plan(request_obj)
    return jsonify(result), 200
