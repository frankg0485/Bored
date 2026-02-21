from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.services.recommend_service import DEFAULT_RADIUS_KM, get_recommend_service

recommend_bp = Blueprint("recommend", __name__)

BRAND_HEADER = ("X-Brand", "Bored-Enough-Thinking")


@recommend_bp.post("/recommend")
def recommend() -> tuple:
    """
    POST /recommend

    The "I'm Bored" button endpoint — returns exactly one activity.

    Request body:
        user_id         (str, required)
        mode            (str, required) — "fuzzy" or "specific"
        text            (str, optional) — Required for specific mode, ignored for fuzzy mode
        lat             (float, optional) — user's current latitude
        lng             (float, optional) — user's current longitude
        radius_km       (float, optional, default 50) — search radius
        exclude_event_ids (list[int], optional)

    Mode behavior:
        - "fuzzy": Uses user's vibe_weights for vibe-based matching (11-dim)
        - "specific": Uses text input to extract categories and generate category embedding (64-dim)

    Response:
        { user_id, top_vibes, location_filtered, decision: { event_id, score,
          distance_km, vibe_match, event } }
    Headers:
        X-Brand: Bored-Enough-Thinking
    """
    payload = request.get_json(silent=True) or {}

    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("'user_id' is required")

    mode = payload.get("mode")
    if not mode:
        raise ValueError("'mode' is required. Must be 'fuzzy' or 'specific'.")
    if mode not in {"fuzzy", "specific"}:
        raise ValueError("'mode' must be either 'fuzzy' or 'specific'.")

    lat = payload.get("lat")
    lng = payload.get("lng")

    if (lat is None) != (lng is None):
        raise ValueError("'lat' and 'lng' must both be provided or both omitted")

    radius_km = float(payload.get("radius_km", DEFAULT_RADIUS_KM))
    exclude_event_ids = [int(i) for i in (payload.get("exclude_event_ids") or [])]
    text = payload.get("text")

    service = get_recommend_service()
    result = service.recommend(
        user_id=user_id,
        mode=mode,
        text=text,
        lat=float(lat) if lat is not None else None,
        lng=float(lng) if lng is not None else None,
        radius_km=radius_km,
        exclude_event_ids=exclude_event_ids,
    )

    response = jsonify(result)
    response.headers[BRAND_HEADER[0]] = BRAND_HEADER[1]
    return response, 200
