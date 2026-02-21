"""
Unit tests for VectorService (F1).
Run with:  pytest tests/test_vector_service.py -v
"""

import math
import pytest
from backend.services.vector_service import VectorService, VIBES, DIM


@pytest.fixture
def vs() -> VectorService:
    return VectorService()


# ── Dimension sanity ─────────────────────────────────────────────────────────

def test_dim_is_11():
    assert DIM == 11
    assert len(VIBES) == 11


# ── event_vector ─────────────────────────────────────────────────────────────

def test_event_vector_single_vibe_is_unit(vs):
    vec = vs.event_vector(["Nightlife"])
    assert abs(_norm(vec) - 1.0) < 1e-9


def test_event_vector_unknown_vibe_ignored(vs):
    vec_known = vs.event_vector(["Culture"])
    vec_unknown = vs.event_vector(["Culture", "MADE_UP_VIBE"])
    assert vec_known == vec_unknown


def test_event_vector_empty_gives_zeros(vs):
    vec = vs.event_vector([])
    assert vec == [0.0] * DIM


def test_event_vector_all_vibes_equal_weight(vs):
    vec = vs.event_vector(VIBES)
    # All components equal after normalisation
    expected = 1.0 / math.sqrt(DIM)
    for v in vec:
        assert abs(v - expected) < 1e-9


# ── user_vector ───────────────────────────────────────────────────────────────

def test_user_vector_is_unit(vs):
    weights = {"Nightlife": 0.8, "Food & Drink": 0.5, "Culture": 0.3}
    vec = vs.user_vector(weights)
    assert abs(_norm(vec) - 1.0) < 1e-9


def test_user_vector_negative_weights_clamped(vs):
    vec = vs.user_vector({"Nightlife": -5.0, "Culture": 0.5})
    # Nightlife should contribute 0, so only Culture dimension is set
    nightlife_idx = VIBES.index("Nightlife")
    assert vec[nightlife_idx] == 0.0


def test_user_vector_empty_gives_zeros(vs):
    vec = vs.user_vector({})
    assert vec == [0.0] * DIM


# ── cosine_similarity ─────────────────────────────────────────────────────────

def test_identical_vectors_score_1(vs):
    v = vs.event_vector(["Culture", "Nightlife"])
    assert abs(vs.cosine_similarity(v, v) - 1.0) < 1e-9


def test_orthogonal_vectors_score_0(vs):
    # "Active & Outdoors" and "Nightlife" are different dimensions → orthogonal
    v1 = vs.event_vector(["Active & Outdoors"])
    v2 = vs.event_vector(["Nightlife"])
    assert abs(vs.cosine_similarity(v1, v2)) < 1e-9


def test_zero_vector_score_is_0(vs):
    v = vs.event_vector(["Culture"])
    z = vs.zero_vector()
    assert vs.cosine_similarity(v, z) == 0.0


def test_partial_overlap_score_between_0_and_1(vs):
    v1 = vs.event_vector(["Culture", "Nightlife"])
    v2 = vs.event_vector(["Culture", "Food & Drink"])
    score = vs.cosine_similarity(v1, v2)
    assert 0.0 < score < 1.0


def test_wrong_dim_raises(vs):
    with pytest.raises(ValueError):
        vs.cosine_similarity([1.0, 0.0], [0.0, 1.0])


# ── rank_events ───────────────────────────────────────────────────────────────

def test_rank_events_best_match_first(vs):
    user = vs.user_vector({"Nightlife": 1.0})
    events = [
        (1, vs.event_vector(["Culture"])),         # no overlap
        (2, vs.event_vector(["Nightlife"])),        # perfect match
        (3, vs.event_vector(["Nightlife", "Food & Drink"])),  # partial
    ]
    ranked = vs.rank_events(user, events)
    assert ranked[0][0] == 2  # perfect match first
    assert ranked[1][0] == 3  # partial second
    assert ranked[2][0] == 1  # no overlap last


# ── group_centroid ────────────────────────────────────────────────────────────

def test_group_centroid_single_user_unchanged(vs):
    uv = vs.user_vector({"Nightlife": 0.8, "Culture": 0.4})
    centroid = vs.group_centroid([uv])
    for a, b in zip(uv, centroid):
        assert abs(a - b) < 1e-9


def test_group_centroid_two_opposite_users(vs):
    u1 = vs.user_vector({"Active & Outdoors": 1.0})
    u2 = vs.user_vector({"Nightlife": 1.0})
    centroid = vs.group_centroid([u1, u2])
    # Centroid should be unit vector in 2-vibe subspace
    assert abs(_norm(centroid) - 1.0) < 1e-9
    # Both vibes should have equal weight
    ao_idx = VIBES.index("Active & Outdoors")
    nl_idx = VIBES.index("Nightlife")
    assert abs(centroid[ao_idx] - centroid[nl_idx]) < 1e-9


def test_group_centroid_empty_returns_zeros(vs):
    assert vs.group_centroid([]) == [0.0] * DIM


# ── veto_nudge ────────────────────────────────────────────────────────────────

def test_veto_nudge_reduces_matching_dimension(vs):
    # Need two vibes so the vetoed one actually shrinks relative to the other.
    # Single-vibe user + normalisation would just bring it back to 1.0.
    uv = vs.user_vector({"Nightlife": 0.8, "Culture": 0.5})
    ev = vs.event_vector(["Nightlife"])
    new_uv = vs.veto_nudge(uv, ev, alpha=0.20)
    nl_idx = VIBES.index("Nightlife")
    cu_idx = VIBES.index("Culture")
    # Nightlife dimension should shrink; Culture should grow (relatively) after renorm
    assert new_uv[nl_idx] < uv[nl_idx]
    assert new_uv[cu_idx] > uv[cu_idx]


def test_veto_nudge_partial_reduction(vs):
    uv = vs.user_vector({"Nightlife": 0.8, "Culture": 0.6})
    ev = vs.event_vector(["Nightlife"])
    new_uv = vs.veto_nudge(uv, ev, alpha=0.10)
    nl_idx = VIBES.index("Nightlife")
    cu_idx = VIBES.index("Culture")
    # Nightlife should decrease, Culture stays unchanged
    assert new_uv[nl_idx] < uv[nl_idx]
    assert abs(new_uv[cu_idx] - uv[cu_idx]) > 0  # re-normalised so culture goes up


def test_veto_nudge_result_is_unit_or_zero(vs):
    uv = vs.user_vector({"Nightlife": 0.6, "Culture": 0.8})
    ev = vs.event_vector(["Nightlife"])
    new_uv = vs.veto_nudge(uv, ev)
    norm = _norm(new_uv)
    assert norm == 0.0 or abs(norm - 1.0) < 1e-9


# ── positive_nudge ────────────────────────────────────────────────────────────

def test_positive_nudge_increases_matching_dimension(vs):
    uv = vs.user_vector({"Culture": 1.0})
    ev = vs.event_vector(["Nightlife"])
    new_uv = vs.positive_nudge(uv, ev, alpha=0.20)
    nl_idx = VIBES.index("Nightlife")
    assert new_uv[nl_idx] > 0.0


# ── Introspection helpers ─────────────────────────────────────────────────────

def test_vector_to_weights_keys_match_vibes(vs):
    vec = vs.event_vector(["Culture", "Nightlife"])
    weights = vs.vector_to_weights(vec)
    assert set(weights.keys()) == set(VIBES)


def test_top_vibes_returns_correct_order(vs):
    uv = vs.user_vector({"Nightlife": 0.9, "Culture": 0.5, "Food & Drink": 0.1})
    top = vs.top_vibes(uv, n=2)
    assert top[0] == "Nightlife"
    assert top[1] == "Culture"


# ── Helper ────────────────────────────────────────────────────────────────────

def _norm(vec):
    return math.sqrt(sum(x * x for x in vec))
