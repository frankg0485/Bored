"""
Integration tests for F5 — POST /recommend.
Run with:  pytest tests/test_recommend.py -v
"""

import hashlib
import pytest

from backend.db.models import Event
from backend.extensions import db
from backend.pipeline.embed import build_event_index
from backend.services.recommend_service import haversine_km


# ── Fixtures / helpers ────────────────────────────────────────────────────────

def _make_event(
    app,
    title,
    vibes,
    lat=None,
    lng=None,
    start_local="2030-06-01T18:00:00",
):
    """Insert and index one event. Returns its DB id."""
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


def _recommend(client, **kwargs):
    return client.post("/recommend", json={"user_id": "u1", **kwargs})


# ── Haversine unit tests (pure math, no app needed) ──────────────────────────

def test_haversine_same_point_is_zero():
    assert haversine_km(33.749, -84.388, 33.749, -84.388) == 0.0


def test_haversine_known_distance():
    # Atlanta ↔ approximate downtown (~1 km apart)
    d = haversine_km(33.749, -84.388, 33.758, -84.388)
    assert 0.9 < d < 1.1


def test_haversine_large_distance():
    # Atlanta ↔ New York (~1200 km)
    d = haversine_km(33.749, -84.388, 40.713, -74.006)
    assert 1_100 < d < 1_300


# ── Basic response shape ──────────────────────────────────────────────────────

def test_recommend_requires_user_id(client):
    resp = client.post("/recommend", json={})
    assert resp.status_code == 400


def test_lat_without_lng_returns_400(client):
    resp = client.post("/recommend", json={"user_id": "u1", "lat": 33.749})
    assert resp.status_code == 400


def test_x_brand_header_present(client, app):
    _make_event(app, "Any Event", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})
    resp = _recommend(client)
    assert resp.headers.get("X-Brand") == "Bored-Enough-Thinking"


def test_response_shape_with_decision(client, app):
    _make_event(app, "Nightlife Event", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})

    body = _recommend(client).get_json()
    assert "user_id" in body
    assert "top_vibes" in body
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
    # No events indexed at all
    body = _recommend(client).get_json()
    assert body["decision"] is None
    assert "message" in body


# ── Ranking: best vibe match wins ────────────────────────────────────────────

def test_best_vibe_match_returned(client, app):
    """User likes Nightlife → Nightlife event should score above Culture event."""
    _make_event(app, "Culture Night",   ["Culture"],   start_local="2030-06-01T18:00:00")
    _make_event(app, "Rooftop Bar",     ["Nightlife"],  start_local="2030-06-02T20:00:00")
    _make_event(app, "Hiking Trail",    ["Active & Outdoors"], start_local="2030-06-03T09:00:00")

    _set_vibes(client, "u1", {"Nightlife": 1.0})
    body = _recommend(client).get_json()

    assert body["decision"] is not None
    assert body["decision"]["event"]["title"] == "Rooftop Bar"


def test_vibe_match_field_lists_overlapping_vibes(client, app):
    """vibe_match should contain only the vibes present in both user profile and event."""
    _make_event(app, "Jazz Night", ["Nightlife", "Culture"])
    _set_vibes(client, "u1", {"Nightlife": 0.9, "Food & Drink": 0.4})

    body = _recommend(client).get_json()
    vibe_match = body["decision"]["vibe_match"]
    assert "Nightlife" in vibe_match
    assert "Culture" not in vibe_match      # user has 0 weight on Culture
    assert "Food & Drink" not in vibe_match  # event has no Food & Drink vibe


def test_top_vibes_reflects_user_profile(client, app):
    _make_event(app, "Any Event", ["Culture"])
    _set_vibes(client, "u1", {"Nightlife": 0.9, "Culture": 0.5, "Food & Drink": 0.2})
    body = _recommend(client).get_json()
    assert body["top_vibes"][0] == "Nightlife"


# ── No user profile fallback ──────────────────────────────────────────────────

def test_no_profile_still_returns_result(client, app):
    """With no profile the engine uses a zero vector; result is still returned."""
    _make_event(app, "Pop-up Event", ["Social"])
    # Note: no call to _set_vibes — user has no profile
    body = client.post("/recommend", json={"user_id": "anonymous"}).get_json()
    # score will be 0 (zero vector) but a result is still returned
    assert body["decision"] is not None
    assert body["decision"]["score"] == 0.0


# ── Location filtering ────────────────────────────────────────────────────────

# Atlanta city centre
ATL_LAT, ATL_LNG = 33.749, -84.388

def test_location_filter_returns_nearby_event(client, app):
    near_id  = _make_event(app, "Near Event",  ["Culture"],
                           lat=33.755, lng=-84.390,  # ~0.7 km from ATL centre
                           start_local="2030-06-01T18:00:00")
    _make_event(app, "Far Event",   ["Culture"],
                lat=34.100, lng=-84.388,             # ~40 km away
                start_local="2030-06-02T18:00:00")

    _set_vibes(client, "u1", {"Culture": 1.0})
    body = _recommend(client, lat=ATL_LAT, lng=ATL_LNG, radius_km=5).get_json()

    assert body["location_filtered"] is True
    assert body["decision"] is not None
    assert body["decision"]["event_id"] == near_id


def test_location_filter_excludes_all_returns_null(client, app):
    # Only a far event in the index
    _make_event(app, "Far Event", ["Culture"],
                lat=34.100, lng=-84.388,
                start_local="2030-06-01T18:00:00")

    _set_vibes(client, "u1", {"Culture": 1.0})
    body = _recommend(client, lat=ATL_LAT, lng=ATL_LNG, radius_km=5).get_json()

    assert body["decision"] is None
    assert "message" in body


def test_distance_km_populated_when_location_given(client, app):
    _make_event(app, "Event A", ["Culture"],
                lat=33.755, lng=-84.390,
                start_local="2030-06-01T18:00:00")

    _set_vibes(client, "u1", {"Culture": 1.0})
    body = _recommend(client, lat=ATL_LAT, lng=ATL_LNG, radius_km=50).get_json()

    assert body["decision"]["distance_km"] is not None
    assert body["decision"]["distance_km"] < 50


def test_distance_km_null_without_location(client, app):
    _make_event(app, "Event B", ["Culture"], lat=33.755, lng=-84.390)
    _set_vibes(client, "u1", {"Culture": 1.0})

    body = _recommend(client).get_json()
    assert body["location_filtered"] is False
    assert body["decision"]["distance_km"] is None


def test_event_without_coordinates_excluded_when_geo_filtering(client, app):
    # Index two events: one with coords, one without
    with_coords    = _make_event(app, "Has Coords",    ["Culture"], lat=33.755, lng=-84.390)
    without_coords = _make_event(app, "No Coords",     ["Culture"])

    _set_vibes(client, "u1", {"Culture": 1.0})
    body = _recommend(client, lat=ATL_LAT, lng=ATL_LNG, radius_km=50).get_json()

    assert body["decision"]["event_id"] == with_coords


# ── Ignored event exclusion ───────────────────────────────────────────────────

def test_ignored_event_not_recommended(client, app):
    eid = _make_event(app, "Ignored Event", ["Nightlife"])
    _set_vibes(client, "u1", {"Nightlife": 1.0})

    # Mark event as ignored
    client.post("/feedback", json={"user_id": "u1", "event_id": eid, "action": "ignore"})

    body = _recommend(client).get_json()
    # No other events → decision should be null
    assert body["decision"] is None


def test_explicit_exclude_event_ids_respected(client, app):
    eid = _make_event(app, "Excluded", ["Culture"])
    _set_vibes(client, "u1", {"Culture": 1.0})

    body = _recommend(client, exclude_event_ids=[eid]).get_json()
    assert body["decision"] is None
