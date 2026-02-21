from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.recommend_service import DEFAULT_RADIUS_KM, get_recommend_service

BRAND_HEADER = ("X-Brand", "Bored-Enough-Thinking")

group_bp = Blueprint("group", __name__)


@group_bp.post("/group/decide")
def group_decide() -> tuple:
    """
    POST /group/decide

    Return the single best event for a group of users.

    The group preference is computed as the centroid (mean) of all members'
    vibe vectors — the mathematical compromise across everyone's tastes.
    Members with no profile contribute a zero vector (neutral dilution).

    Request body:
        user_ids       (list[str], required, >= 2 entries)
        lat            (float, optional)
        lng            (float, optional)
        radius_km      (float, optional, default 50)
        exclude_event_ids (list[int], optional)

    Response:
        {
          "user_ids":            [...],
          "centroid_top_vibes":  [...],   # group's top-3 vibes
          "per_user_top_vibes":  {...},   # each member's top-3
          "location_filtered":   bool,
          "decision": {
            "event_id":    int,
            "score":       float,
            "distance_km": float | null,
            "vibe_match":  [...],
            "event":       {...}
          } | null,
          "message": str          # only present when decision is null
        }
    """
    payload = request.get_json(silent=True) or {}

    # ── user_ids ──────────────────────────────────────────────────────────────
    user_ids = payload.get("user_ids")
    if not user_ids or not isinstance(user_ids, list):
        raise ValueError("'user_ids' must be a non-empty list")
    if len(user_ids) < 2:
        raise ValueError("'user_ids' must contain at least 2 members")
    user_ids = [str(u) for u in user_ids]

    # ── location ──────────────────────────────────────────────────────────────
    lat = payload.get("lat")
    lng = payload.get("lng")
    if (lat is None) != (lng is None):
        raise ValueError("'lat' and 'lng' must both be provided or both omitted")
    if lat is not None:
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            raise ValueError("'lat' and 'lng' must be numbers")

    try:
        radius_km = float(payload.get("radius_km", DEFAULT_RADIUS_KM))
    except (TypeError, ValueError):
        raise ValueError("'radius_km' must be a number")

    # ── exclusions ────────────────────────────────────────────────────────────
    raw_exclude = payload.get("exclude_event_ids") or []
    try:
        exclude_event_ids = [int(e) for e in raw_exclude]
    except (TypeError, ValueError):
        raise ValueError("'exclude_event_ids' must be a list of integers")

    # ── delegate ──────────────────────────────────────────────────────────────
    service = get_recommend_service()
    result = service.recommend_for_group(
        user_ids=user_ids,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        exclude_event_ids=exclude_event_ids,
    )

    resp = jsonify(result)
    resp.headers[BRAND_HEADER[0]] = BRAND_HEADER[1]
    return resp, 200
