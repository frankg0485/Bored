"""
Integration tests for F6 — POST /feedback/veto.
Run with:  pytest tests/test_feedback_veto.py -v
"""

import hashlib
import math
import pytest

from backend.db.models import Event, Feedback, UserProfile
from backend.extensions import db
from backend.pipeline.embed import build_event_index
from backend.services.vector_service import VIBES


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_event(app, title, vibes, start_local="2030-06-01T18:00:00"):
    with app.app_context():
        h = hashlib.sha256(f"{title.lower()}|{start_local}".encode()).hexdigest()
        ev = Event(
            event_hash=h,
            title=title,
            start_local=start_local,
            vibes=vibes,
            categories=[],
        )
        db.session.add(ev)
        db.session.commit()
        eid = ev.id
        build_event_index(event_ids=[eid])
        return eid


def _set_vibes(client, user_id, vibe_weights):
    return client.post("/user/interests", json={
        "user_id": user_id,
        "vibe_weights": vibe_weights,
    })


def _veto(client, user_id, event_id, **kwargs):
    return client.post("/feedback/veto", json={
        "user_id": user_id,
        "event_id": event_id,
        **kwargs,
    })


def _get_profile(app, user_id) -> UserProfile | None:
    with app.app_context():
        return db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()


def _norm(vec):
    return math.sqrt(sum(x * x for x in vec))


# ── Validation ────────────────────────────────────────────────────────────────

def test_missing_user_id_returns_400(client):
    resp = client.post("/feedback/veto", json={"event_id": 1})
    assert resp.status_code == 400


def test_missing_event_id_returns_400(client):
    resp = client.post("/feedback/veto", json={"user_id": "u1"})
    assert resp.status_code == 400


def test_nonexistent_event_returns_400(client):
    resp = _veto(client, "u1", 999_999)
    assert resp.status_code == 400


def test_invalid_alpha_returns_400(client, app):
    eid = _make_event(app, "Test", ["Culture"])
    resp = _veto(client, "u1", eid, alpha=1.5)
    assert resp.status_code == 400


def test_zero_alpha_returns_400(client, app):
    eid = _make_event(app, "Test Zero", ["Culture"])
    resp = _veto(client, "u1", eid, alpha=0.0)
    assert resp.status_code == 400


# ── Response shape ────────────────────────────────────────────────────────────

def test_response_shape(client, app):
    eid = _make_event(app, "Shape Test", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 0.9})

    body = _veto(client, "u1", eid).get_json()
    assert body["status"] == "ok"
    assert body["user_id"] == "u1"
    assert body["event_id"] == eid
    assert "vibe_penalty" in body
    assert "vibe_weights" in body
    assert "top_vibes" in body


# ── Vibe weights reduction ────────────────────────────────────────────────────

def test_matching_vibe_weight_is_reduced(client, app):
    eid = _make_event(app, "Bar Night", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 0.8, "Culture": 0.5})

    body = _veto(client, "u1", eid, alpha=0.20).get_json()

    # Nightlife weight should have decreased (0.8 * 0.8 = 0.64)
    assert body["vibe_weights"]["Nightlife"] == pytest.approx(0.64, rel=1e-5)
    # Culture untouched
    assert body["vibe_weights"]["Culture"] == pytest.approx(0.5, rel=1e-5)


def test_vibe_penalty_lists_only_penalised_vibes(client, app):
    eid = _make_event(app, "Hike", ["Active & Outdoors"])
    _set_vibes(client, "u1", {"Nightlife": 0.9, "Active & Outdoors": 0.3})

    body = _veto(client, "u1", eid).get_json()
    assert "Active & Outdoors" in body["vibe_penalty"]
    assert "Nightlife" not in body["vibe_penalty"]


def test_vibe_not_in_user_weights_not_penalised(client, app):
    # Event has Nightlife vibe but user has no Nightlife weight at all
    eid = _make_event(app, "Club", ["Nightlife"])
    _set_vibes(client, "u1", {"Culture": 0.8})

    body = _veto(client, "u1", eid).get_json()
    # Nothing to penalise — penalty list should be empty
    assert body["vibe_penalty"] == []
    # Culture weight unchanged
    assert body["vibe_weights"].get("Culture") == pytest.approx(0.8, rel=1e-5)


def test_vibe_weight_never_goes_negative(client, app):
    eid = _make_event(app, "Full Penalty", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 0.1})

    # Even with alpha=1.0 the weight should clamp at 0
    body = _veto(client, "u1", eid, alpha=1.0).get_json()
    assert body["vibe_weights"].get("Nightlife", 0.0) >= 0.0


def test_custom_alpha_scales_penalty(client, app):
    eid_a = _make_event(app, "Event A", ["Culture"], start_local="2030-01-01T18:00:00")
    eid_b = _make_event(app, "Event B", ["Culture"], start_local="2030-01-02T18:00:00")

    _set_vibes(client, "ua", {"Culture": 0.8})
    _set_vibes(client, "ub", {"Culture": 0.8})

    body_a = _veto(client, "ua", eid_a, alpha=0.10).get_json()
    body_b = _veto(client, "ub", eid_b, alpha=0.50).get_json()

    # Larger alpha → bigger penalty
    assert body_b["vibe_weights"]["Culture"] < body_a["vibe_weights"]["Culture"]


# ── Embedding update ──────────────────────────────────────────────────────────

def test_embedding_updated_after_veto(client, app):
    eid = _make_event(app, "Embed Test", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 0.8, "Culture": 0.5})

    profile_before = _get_profile(app, "u1")
    emb_before = list(profile_before.embedding)

    _veto(client, "u1", eid)

    profile_after = _get_profile(app, "u1")
    emb_after = list(profile_after.embedding)

    assert emb_before != emb_after


def test_embedding_is_still_unit_length_after_veto(client, app):
    eid = _make_event(app, "Unit Test", ["Nightlife", "Culture"])
    _set_vibes(client, "u1", {"Nightlife": 0.9, "Culture": 0.6, "Food & Drink": 0.3})

    _veto(client, "u1", eid)

    profile = _get_profile(app, "u1")
    norm = _norm(profile.embedding)
    # Either unit length (weights remain) or zero (fully penalised)
    assert norm == pytest.approx(0.0, abs=1e-9) or norm == pytest.approx(1.0, abs=1e-9)


# ── Ignored list ──────────────────────────────────────────────────────────────

def test_vetoed_event_added_to_ignored(client, app):
    eid = _make_event(app, "To Ignore", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 0.8})

    _veto(client, "u1", eid)

    profile = _get_profile(app, "u1")
    assert eid in profile.ignored_event_ids


def test_veto_excludes_event_from_recommend(client, app):
    eid = _make_event(app, "Vetoed Event", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})

    _veto(client, "u1", eid)

    body = client.post("/recommend", json={"user_id": "u1"}).get_json()
    assert body["decision"] is None  # only event was vetoed → nothing left


# ── Feedback record ───────────────────────────────────────────────────────────

def test_veto_logs_feedback_record(client, app):
    eid = _make_event(app, "Logged Event", ["Social"])
    _set_vibes(client, "u1", {"Social": 0.7})

    _veto(client, "u1", eid)

    with app.app_context():
        record = (
            db.session.query(Feedback)
            .filter_by(user_id="u1", event_id=eid, action="veto")
            .one_or_none()
        )
    assert record is not None


# ── No prior profile ──────────────────────────────────────────────────────────

def test_veto_creates_profile_if_missing(client, app):
    eid = _make_event(app, "New User Event", ["Travel"])

    body = _veto(client, "brand_new_user", eid).get_json()

    assert body["status"] == "ok"
    profile = _get_profile(app, "brand_new_user")
    assert profile is not None
    assert eid in profile.ignored_event_ids


# ── Event with no vibes ───────────────────────────────────────────────────────

def test_veto_on_event_with_no_vibes_is_harmless(client, app):
    """Event with empty vibes list should not crash; embedding stays unchanged."""
    eid = _make_event(app, "No Vibes Event", [])
    _set_vibes(client, "u1", {"Nightlife": 0.8})

    profile_before = _get_profile(app, "u1")
    emb_before = list(profile_before.embedding)

    body = _veto(client, "u1", eid).get_json()
    assert body["status"] == "ok"
    assert body["vibe_penalty"] == []

    profile_after = _get_profile(app, "u1")
    # Embedding unchanged because no vibes to penalise
    assert profile_after.embedding == emb_before
    # Event still gets added to ignored
    assert eid in profile_after.ignored_event_ids
