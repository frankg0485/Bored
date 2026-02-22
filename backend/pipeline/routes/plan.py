from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.plan_service import PlanRequest, get_plan_service


plan_bp = Blueprint("plan", __name__)


@plan_bp.post("/plan")
def plan() -> tuple:
    """
    POST /plan

    Get a ranked list of personalized upcoming events for a user.

    Request body:
        user_id (str, required)
        text (str, optional) - Natural language description of interests
        tags (list[str], optional) - Additional category filters
        k (int, optional) - Number of results to return
        candidate_k (int, optional) - Number of candidates to consider
        days_ahead (int, optional) - Number of days to look ahead
        exclude_event_ids (list[int], optional) - Events to exclude
        lat (float, optional) - User's latitude for geo-filtering
        lng (float, optional) - User's longitude for geo-filtering
        radius_km (float, optional) - Search radius in kilometers (default: 50)
    """
    payload = request.get_json(silent=True) or {}

    # Parse location parameters
    lat = payload.get("lat")
    lng = payload.get("lng")
    if lat is not None:
        lat = float(lat)
    if lng is not None:
        lng = float(lng)

    request_obj = PlanRequest(
        user_id=payload.get("user_id", ""),
        text=payload.get("text"),
        tags=payload.get("tags"),
        lat=lat,
        lng=lng,
        radius_km=float(payload["radius_km"]) if payload.get("radius_km") is not None else None,
        k=payload.get("k"),
        candidate_k=payload.get("candidate_k"),
        days_ahead=payload.get("days_ahead"),
        exclude_event_ids=payload.get("exclude_event_ids"),
    )

    service = get_plan_service()
    result = service.plan(request_obj)
    return jsonify(result), 200
