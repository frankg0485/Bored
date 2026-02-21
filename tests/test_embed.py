"""
Unit tests for F3 — event indexing with 11-dim vibe vectors.
Run with:  pytest tests/test_embed.py -v
"""

import math
import pytest

from backend.db.models import Event
from backend.extensions import db
from backend.pipeline.embed import build_event_index
from backend.services.vector_service import VIBES, DIM
from backend.services.vector_store import InMemoryVectorStore


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_event(app, title, vibes, parent_category=None, start_local="2030-01-01T18:00:00"):
    """Insert a minimal Event row and return its id."""
    with app.app_context():
        import hashlib
        event_hash = hashlib.sha256(f"{title.lower()}|{start_local}".encode()).hexdigest()
        ev = Event(
            event_hash=event_hash,
            title=title,
            start_local=start_local,
            vibes=vibes,
            parent_category=parent_category,
            categories=[],
        )
        db.session.add(ev)
        db.session.commit()
        return ev.id


def _get_stored_vector(app, event_id) -> list[float] | None:
    """Pull the stored vector for event_id out of the InMemoryVectorStore."""
    with app.app_context():
        store: InMemoryVectorStore = app.extensions["vector_store"]
        point = store._points.get(event_id)
        return point.vector if point else None


def _get_stored_payload(app, event_id) -> dict | None:
    with app.app_context():
        store: InMemoryVectorStore = app.extensions["vector_store"]
        point = store._points.get(event_id)
        return point.payload if point else None


def _norm(vec):
    return math.sqrt(sum(x * x for x in vec))


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_indexed_count_matches_events(app):
    """build_event_index returns the right count."""
    _make_event(app, "Event A", ["Nightlife"])
    _make_event(app, "Event B", ["Culture", "Active & Outdoors"])

    with app.app_context():
        result = build_event_index()

    assert result["indexed"] == 2


def test_single_vibe_produces_unit_vector(app):
    """An event with one vibe should have a unit vector in that dimension."""
    eid = _make_event(app, "Nightlife Event", ["Nightlife"])

    with app.app_context():
        build_event_index()

    vec = _get_stored_vector(app, eid)
    assert vec is not None
    assert len(vec) == DIM
    assert abs(_norm(vec) - 1.0) < 1e-9

    nl_idx = VIBES.index("Nightlife")
    assert abs(vec[nl_idx] - 1.0) < 1e-9
    # All other dims should be 0
    for i, v in enumerate(vec):
        if i != nl_idx:
            assert v == 0.0


def test_multi_vibe_vector_is_unit(app):
    """An event with multiple vibes still produces a unit vector."""
    eid = _make_event(app, "Culture Night", ["Culture", "Nightlife", "Food & Drink"])

    with app.app_context():
        build_event_index()

    vec = _get_stored_vector(app, eid)
    assert abs(_norm(vec) - 1.0) < 1e-9


def test_no_vibes_produces_zero_vector(app):
    """An event with no vibes gets a zero vector (invisible to recommendations)."""
    eid = _make_event(app, "Uncategorised Event", [])

    with app.app_context():
        build_event_index()

    vec = _get_stored_vector(app, eid)
    assert vec == [0.0] * DIM


def test_unknown_vibe_ignored(app):
    """Unrecognised vibe strings are silently dropped."""
    eid_known   = _make_event(app, "Known",   ["Culture"])
    eid_unknown = _make_event(app, "Unknown", ["Culture", "MADE_UP"])

    with app.app_context():
        build_event_index()

    vec_known   = _get_stored_vector(app, eid_known)
    vec_unknown = _get_stored_vector(app, eid_unknown)
    assert vec_known == vec_unknown


def test_payload_contains_vibes_and_parent_category(app):
    """The vector store payload includes vibes and parent_category."""
    eid = _make_event(
        app,
        "Rooftop Bar",
        ["Nightlife", "Food & Drink"],
        parent_category="Dining and Drinking",
    )

    with app.app_context():
        build_event_index()

    payload = _get_stored_payload(app, eid)
    assert payload is not None
    assert payload["vibes"] == ["Nightlife", "Food & Drink"]
    assert payload["parent_category"] == "Dining and Drinking"


def test_payload_contains_standard_fields(app):
    """Payload still has the core fields the recommendation engine reads."""
    eid = _make_event(app, "Art Show", ["Culture"], start_local="2030-06-15T19:00:00")

    with app.app_context():
        build_event_index()

    payload = _get_stored_payload(app, eid)
    assert "event_id" in payload
    assert "title" in payload
    assert "start_local" in payload
    assert "start_time_epoch" in payload
    assert payload["title"] == "Art Show"
    assert payload["start_time_epoch"] is not None


def test_partial_index_by_event_ids(app):
    """build_event_index(event_ids=[...]) only indexes the specified events."""
    eid_a = _make_event(app, "Event Alpha", ["Active & Outdoors"])
    eid_b = _make_event(app, "Event Beta",  ["Shopping"])

    with app.app_context():
        result = build_event_index(event_ids=[eid_a])

    assert result["indexed"] == 1
    # Only eid_a should be in the store
    assert _get_stored_vector(app, eid_a) is not None
    assert _get_stored_vector(app, eid_b) is None


def test_different_vibes_produce_different_vectors(app):
    """Two events with different vibes should have different vectors."""
    eid_a = _make_event(app, "Outdoors", ["Active & Outdoors"])
    eid_b = _make_event(app, "Nightlife", ["Nightlife"])

    with app.app_context():
        build_event_index()

    vec_a = _get_stored_vector(app, eid_a)
    vec_b = _get_stored_vector(app, eid_b)
    assert vec_a != vec_b


def test_same_vibes_produce_identical_vectors(app):
    """Two events with the same vibes get identical vectors."""
    eid_a = _make_event(app, "Bar A", ["Nightlife"])
    eid_b = _make_event(app, "Bar B", ["Nightlife"], start_local="2030-02-01T20:00:00")

    with app.app_context():
        build_event_index()

    assert _get_stored_vector(app, eid_a) == _get_stored_vector(app, eid_b)
