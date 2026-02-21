"""
Integration tests for F7 — POST /group/decide.
Run with:  pytest tests/test_group_decide.py -v
"""

import hashlib
import pytest

from backend.db.models import Event
from backend.extensions import db
from backend.pipeline.embed import build_event_index


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_event(app, title, vibes, lat=None, lng=None, start_local="2030-06-01T18:00:00"):
    with app.app_context():
        h = hashlib.sha256(f"{title.lower()}|{start_local}".encode()).hexdigest()
        ev = Event(
            event_hash=h,
            title=title,
            start_local=start_local,
            vibes=vibes,
            categories=[],
            lat=lat,
            lng=lng,
        )
        db.session.add(ev)
        db.session.commit()
        eid = ev.id
        build_event_index(event_ids=[eid])
        return eid


def _set_vibes(client, user_id, vibe_weights):
    client.post("/user/interests", json={"user_id": user_id, "vibe_weights": vibe_weights})


def _decide(client, user_ids, **kwargs):
    return client.post("/group/decide", json={"user_ids": user_ids, **kwargs})


# ── Validation ────────────────────────────────────────────────────────────────

def test_missing_user_ids_returns_400(client):
    resp = client.post("/group/decide", json={})
    assert resp.status_code == 400


def test_single_user_id_returns_400(client):
    resp = _decide(client, ["u1"])
    assert resp.status_code == 400


def test_non_list_user_ids_returns_400(client):
    resp = client.post("/group/decide", json={"user_ids": "u1"})
    assert resp.status_code == 400


def test_lat_without_lng_returns_400(client):
    resp = _decide(client, ["u1", "u2"], lat=33.749)
    assert resp.status_code == 400


def test_lng_without_lat_returns_400(client):
    resp = _decide(client, ["u1", "u2"], lng=-84.388)
    assert resp.status_code == 400


# ── X-Brand header ────────────────────────────────────────────────────────────

def test_x_brand_header_present(client, app):
    _make_event(app, "Brand Test Event", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})
    resp = _decide(client, ["u1", "u2"])
    assert resp.headers.get("X-Brand") == "Bored-Enough-Thinking"


# ── Response shape ────────────────────────────────────────────────────────────

def test_response_shape_with_decision(client, app):
    _make_event(app, "Nightlife Event", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})
    _set_vibes(client, "u2", {"Nightlife": 0.8, "Culture": 0.2})

    body = _decide(client, ["u1", "u2"]).get_json()

    assert "user_ids" in body
    assert "centroid_top_vibes" in body
    assert "per_user_top_vibes" in body
    assert "location_filtered" in body
    assert "decision" in body

    d = body["decision"]
    assert d is not None
    assert "event_id" in d
    assert "score" in d
    assert "distance_km" in d
    assert "vibe_match" in d
    assert "event" in d


def test_response_shape_no_events(client):
    body = _decide(client, ["u1", "u2"]).get_json()
    assert body["decision"] is None
    assert "message" in body


def test_user_ids_echoed_in_response(client, app):
    _make_event(app, "Echo Test", ["Social"])
    _set_vibes(client, "alice", {"Social": 1.0})
    _set_vibes(client, "bob", {"Social": 0.9})

    body = _decide(client, ["alice", "bob"]).get_json()
    assert set(body["user_ids"]) == {"alice", "bob"}


def test_per_user_top_vibes_contains_all_members(client, app):
    _make_event(app, "Multi User", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Nightlife": 1.0})
    _set_vibes(client, "u3", {"Food & Drink": 1.0})

    body = _decide(client, ["u1", "u2", "u3"]).get_json()
    assert "u1" in body["per_user_top_vibes"]
    assert "u2" in body["per_user_top_vibes"]
    assert "u3" in body["per_user_top_vibes"]


# ── Centroid logic ────────────────────────────────────────────────────────────

def test_centroid_picks_event_matching_group_consensus(client, app):
    """
    u1 loves Nightlife, u2 loves Culture.
    Event has both — centroid should still surface it.
    """
    eid = _make_event(app, "Jazz Bar", ["Nightlife", "Culture"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})

    body = _decide(client, ["u1", "u2"]).get_json()
    assert body["decision"] is not None
    assert body["decision"]["event_id"] == eid


def test_best_vibe_match_for_group_wins(client, app):
    """
    u1 likes Nightlife, u2 likes Food & Drink.
    Index has a pure Nightlife event and a mixed Nightlife+Food event.
    The mixed event should score higher for the group.
    """
    _make_event(app, "Pure Bar",    ["Nightlife"],                start_local="2030-07-01T20:00:00")
    mixed = _make_event(app, "Food & Drinks Bar", ["Nightlife", "Food & Drink"], start_local="2030-07-02T20:00:00")

    _set_vibes(client, "u1", {"Nightlife": 1.0})
    _set_vibes(client, "u2", {"Food & Drink": 1.0})

    body = _decide(client, ["u1", "u2"]).get_json()
    assert body["decision"]["event_id"] == mixed


def test_member_without_profile_contributes_zero_vector(client, app):
    """
    u2 has no profile; group centroid is diluted but u1's preferences still dominate.
    """
    eid = _make_event(app, "Culture Fest", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})
    # u2 has no profile at all

    body = _decide(client, ["u1", "u2"]).get_json()
    # u2's zero vector dilutes the centroid but u1's preferences survive
    assert body["decision"] is not None
    assert body["per_user_top_vibes"]["u2"] == []


# ── Exclusion / ignored list union ───────────────────────────────────────────

def test_explicit_exclude_event_ids_respected(client, app):
    eid = _make_event(app, "Excluded Event", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})

    body = _decide(client, ["u1", "u2"], exclude_event_ids=[eid]).get_json()
    assert body["decision"] is None


def test_per_member_ignored_events_excluded(client, app):
    """Event ignored by one member should not surface for the group."""
    eid = _make_event(app, "Ignored by u1", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})
    _set_vibes(client, "u2", {"Nightlife": 1.0})

    # u1 ignores the event via feedback
    client.post("/feedback", json={"user_id": "u1", "event_id": eid, "action": "ignore"})

    body = _decide(client, ["u1", "u2"]).get_json()
    assert body["decision"] is None  # only event → excluded due to u1's ignore list


# ── Location filtering ────────────────────────────────────────────────────────

ATL_LAT, ATL_LNG = 33.749, -84.388


def test_location_filter_returns_nearby_event(client, app):
    near = _make_event(app, "Near Venue", ["Social"],
                       lat=33.755, lng=-84.390, start_local="2030-06-01T18:00:00")
    _make_event(app, "Far Venue", ["Social"],
                lat=34.100, lng=-84.388, start_local="2030-06-02T18:00:00")

    _set_vibes(client, "u1", {"Social": 1.0})
    _set_vibes(client, "u2", {"Social": 1.0})

    body = _decide(client, ["u1", "u2"], lat=ATL_LAT, lng=ATL_LNG, radius_km=5).get_json()
    assert body["location_filtered"] is True
    assert body["decision"]["event_id"] == near


def test_location_filter_excludes_all_returns_null(client, app):
    _make_event(app, "Far Only", ["Culture"],
                lat=34.100, lng=-84.388, start_local="2030-06-01T18:00:00")

    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})

    body = _decide(client, ["u1", "u2"], lat=ATL_LAT, lng=ATL_LNG, radius_km=5).get_json()
    assert body["decision"] is None
    assert "message" in body


def test_distance_km_populated_when_location_given(client, app):
    _make_event(app, "Located Event", ["Culture"],
                lat=33.755, lng=-84.390, start_local="2030-06-01T18:00:00")

    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})

    body = _decide(client, ["u1", "u2"], lat=ATL_LAT, lng=ATL_LNG, radius_km=50).get_json()
    assert body["decision"]["distance_km"] is not None
    assert body["decision"]["distance_km"] < 50


def test_distance_km_null_without_location(client, app):
    _make_event(app, "No Location Request", ["Culture"],
                lat=33.755, lng=-84.390)

    _set_vibes(client, "u1", {"Culture": 1.0})
    _set_vibes(client, "u2", {"Culture": 1.0})

    body = _decide(client, ["u1", "u2"]).get_json()
    assert body["location_filtered"] is False
    assert body["decision"]["distance_km"] is None


# ── Three-member group ────────────────────────────────────────────────────────

def test_three_member_group_returns_result(client, app):
    _make_event(app, "Group of 3 Event", ["Active & Outdoors", "Social"])
    _set_vibes(client, "ua", {"Active & Outdoors": 1.0})
    _set_vibes(client, "ub", {"Social": 1.0})
    _set_vibes(client, "uc", {"Active & Outdoors": 0.5, "Social": 0.5})

    body = _decide(client, ["ua", "ub", "uc"]).get_json()
    assert body["decision"] is not None
    assert set(body["user_ids"]) == {"ua", "ub", "uc"}
