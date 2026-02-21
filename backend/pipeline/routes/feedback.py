# handles user feedback  like save etc

from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.db.models import Feedback, UserProfile
from backend.extensions import db
from backend.services.plan_service import get_plan_service


ALLOWED_ACTIONS = {"save", "like", "ignore"}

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
