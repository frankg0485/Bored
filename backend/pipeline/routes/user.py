from __future__ import annotations

from flask import Blueprint, jsonify, request


user_bp = Blueprint("user", __name__, url_prefix="/user")


@user_bp.post("/interests")
def user_interests() -> tuple:
    """
    POST /user/interests

    Legacy endpoint - currently a no-op placeholder.
    User preferences are now managed via text/tags in /plan and /recommend endpoints.

    Request body:
        user_id (str, required)
    """
    payload = request.get_json(silent=True) or {}
    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("'user_id' is required")

    return jsonify({"user_id": user_id, "message": "This endpoint is currently a no-op"}), 200
