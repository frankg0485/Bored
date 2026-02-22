from __future__ import annotations

from flask import Blueprint, jsonify

from backend.db.models import Event
from backend.extensions import db

categories_bp = Blueprint("categories", __name__)


@categories_bp.get("/categories")
def list_categories() -> tuple:
    """
    GET /categories

    Returns all unique category tags currently in use by events,
    sorted alphabetically.
    """
    events = db.session.query(Event.categories).all()
    category_set: set[str] = set()
    for (cats,) in events:
        if cats:
            category_set.update(cats)

    return jsonify({"categories": sorted(category_set)}), 200
