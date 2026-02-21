from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from backend.pipeline.embed import build_event_index
from backend.pipeline.ingest import ingest_source


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.post("/ingest")
def admin_ingest() -> tuple:
    payload = request.get_json(silent=True) or {}
    source = payload.get("source")
    source_name = payload.get("source_name")
    build_index = bool(payload.get("build_index", True))

    if not source:
        raise ValueError("'source' is required")

    stats = ingest_source(
        source_path=source,
        source_name=source_name,
        enable_gemini=bool(current_app.config.get("ENABLE_GEMINI", False)),
    )
    response = {"ingest": stats}

    if build_index:
        response["index"] = build_event_index()

    return jsonify(response), 200
