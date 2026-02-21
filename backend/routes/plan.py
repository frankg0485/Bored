from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.plan_service import PlanRequest, get_plan_service


plan_bp = Blueprint("plan", __name__)


@plan_bp.post("/plan")
def plan() -> tuple:
    payload = request.get_json(silent=True) or {}

    request_obj = PlanRequest(
        user_id=payload.get("user_id", ""),
        text=payload.get("text"),
        tags=payload.get("tags"),
        k=payload.get("k"),
        candidate_k=payload.get("candidate_k"),
        days_ahead=payload.get("days_ahead"),
        budget_min=payload.get("budget_min"),
        budget_max=payload.get("budget_max"),
        exclude_event_ids=payload.get("exclude_event_ids"),
    )

    service = get_plan_service()
    result = service.plan(request_obj)
    return jsonify(result), 200
