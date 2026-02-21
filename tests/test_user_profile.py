"""
Unit tests for F4 — user vibe profile via POST /user/interests.
Run with:  pytest tests/test_user_profile.py -v
"""

import math
import pytest

from backend.db.models import UserProfile
from backend.extensions import db
from backend.services.vector_service import VIBES, DIM


# ── Helpers ───────────────────────────────────────────────────────────────────

def _post_interests(client, payload):
    return client.post("/user/interests", json=payload)


def _get_profile(app, user_id) -> UserProfile | None:
    with app.app_context():
        return db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()


def _norm(vec):
    return math.sqrt(sum(x * x for x in vec))


# ── Basic vibe_weights acceptance ─────────────────────────────────────────────

def test_vibe_weights_accepted_and_stored(client, app):
    resp = _post_interests(client, {
        "user_id": "u_vibe",
        "vibe_weights": {"Nightlife": 0.9, "Food & Drink": 0.4},
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["vibe_weights"] == {"Nightlife": 0.9, "Food & Drink": 0.4}

    profile = _get_profile(app, "u_vibe")
    assert profile.vibe_weights == {"Nightlife": 0.9, "Food & Drink": 0.4}


def test_vibe_weights_produce_unit_embedding(client, app):
    _post_interests(client, {
        "user_id": "u_unit",
        "vibe_weights": {"Nightlife": 0.9, "Culture": 0.5},
    })
    profile = _get_profile(app, "u_unit")
    assert profile.embedding is not None
    assert len(profile.embedding) == DIM
    assert abs(_norm(profile.embedding) - 1.0) < 1e-9


def test_top_vibes_returned_in_order(client):
    resp = _post_interests(client, {
        "user_id": "u_top",
        "vibe_weights": {"Nightlife": 0.9, "Culture": 0.5, "Food & Drink": 0.2},
    })
    body = resp.get_json()
    assert body["top_vibes"][0] == "Nightlife"
    assert body["top_vibes"][1] == "Culture"


def test_unknown_vibes_silently_ignored(client, app):
    resp = _post_interests(client, {
        "user_id": "u_unknown",
        "vibe_weights": {"Nightlife": 0.8, "MADE_UP_VIBE": 999.0},
    })
    assert resp.status_code == 200
    profile = _get_profile(app, "u_unknown")
    # MADE_UP_VIBE should not affect the embedding (VectorService ignores it)
    nl_idx = VIBES.index("Nightlife")
    assert profile.embedding[nl_idx] > 0.0


def test_invalid_vibe_weights_type_returns_400(client):
    resp = _post_interests(client, {
        "user_id": "u_bad",
        "vibe_weights": ["Nightlife", "Culture"],  # should be a dict, not a list
    })
    assert resp.status_code == 400


# ── vibe_weights merge across calls ──────────────────────────────────────────

def test_vibe_weights_merge_on_second_call(client, app):
    """Each call merges into existing weights; later values overwrite per-vibe."""
    _post_interests(client, {
        "user_id": "u_merge",
        "vibe_weights": {"Nightlife": 0.8, "Culture": 0.3},
    })
    _post_interests(client, {
        "user_id": "u_merge",
        "vibe_weights": {"Culture": 0.9, "Food & Drink": 0.5},  # Culture overwritten
    })
    profile = _get_profile(app, "u_merge")
    assert profile.vibe_weights["Nightlife"] == 0.8   # untouched
    assert profile.vibe_weights["Culture"] == 0.9     # overwritten
    assert profile.vibe_weights["Food & Drink"] == 0.5  # new


# ── Backward compat: no vibe_weights → legacy tag path still works ────────────

def test_legacy_tags_still_work_without_vibe_weights(client, app):
    resp = _post_interests(client, {
        "user_id": "u_legacy",
        "text": "I love jazz and art galleries",
        "tags": ["music", "art"],
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert "music" in body["categories"]
    assert body["vibe_weights"] == {}  # nothing stored

    profile = _get_profile(app, "u_legacy")
    assert profile.embedding is not None
    assert len(profile.embedding) == DIM  # still produces 11-dim vector


# ── Response shape ────────────────────────────────────────────────────────────

def test_response_contains_all_expected_fields(client):
    resp = _post_interests(client, {
        "user_id": "u_fields",
        "vibe_weights": {"Active & Outdoors": 1.0},
        "saved_event_ids": [10, 20],
    })
    body = resp.get_json()
    assert "user_id" in body
    assert "vibe_weights" in body
    assert "top_vibes" in body
    assert "categories" in body
    assert "saved_event_ids" in body
    assert "ignored_event_ids" in body


# ── Embedding correctness ─────────────────────────────────────────────────────

def test_different_vibe_weights_produce_different_embeddings(client, app):
    _post_interests(client, {"user_id": "u_diff_a", "vibe_weights": {"Nightlife": 1.0}})
    _post_interests(client, {"user_id": "u_diff_b", "vibe_weights": {"Active & Outdoors": 1.0}})

    a = _get_profile(app, "u_diff_a").embedding
    b = _get_profile(app, "u_diff_b").embedding
    assert a != b


def test_same_vibe_weights_produce_same_embedding(client, app):
    weights = {"Nightlife": 0.7, "Culture": 0.5}
    _post_interests(client, {"user_id": "u_same_a", "vibe_weights": weights})
    _post_interests(client, {"user_id": "u_same_b", "vibe_weights": weights})

    a = _get_profile(app, "u_same_a").embedding
    b = _get_profile(app, "u_same_b").embedding
    assert a == b


def test_missing_user_id_returns_400(client):
    resp = _post_interests(client, {"vibe_weights": {"Nightlife": 0.9}})
    assert resp.status_code == 400
