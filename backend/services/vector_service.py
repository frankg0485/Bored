"""
VectorService — 11-dimensional vibe preference engine.

The 11 vibes map directly to categories_v3.csv / categories.json.
Each dimension represents one vibe; values are non-negative floats
normalised to a unit vector.

Typical usage:
    vs = VectorService()

    # Build an event vector from its vibes list
    ev = vs.event_vector(["Nightlife", "Culture"])

    # Build a user vector from onboarding swipe weights
    uv = vs.user_vector({"Nightlife": 0.9, "Food & Drink": 0.4})

    # Rank similarity
    score = vs.cosine_similarity(uv, ev)

    # Group: find the mathematical middle of multiple users
    centroid = vs.group_centroid([uv1, uv2, uv3])

    # Veto: nudge user away from a disliked activity
    new_uv = vs.veto_nudge(uv, ev)
"""

from __future__ import annotations

import math

# ── Canonical vibe order (sorted, matches load_categories_v3 output) ──────────
VIBES: list[str] = [
    "Active & Outdoors",
    "Chill & Study",
    "Culture",
    "Food & Drink",
    "Fun & Games",
    "Health",
    "Nightlife",
    "Professional",
    "Shopping",
    "Social",
    "Travel",
]

DIM: int = len(VIBES)  # 11
VIBE_INDEX: dict[str, int] = {v: i for i, v in enumerate(VIBES)}

# How hard a veto pushes the user vector away (fraction of the event component)
DEFAULT_VETO_ALPHA: float = 0.20


# ── Helpers ───────────────────────────────────────────────────────────────────

def _l2_norm(vec: list[float]) -> float:
    return math.sqrt(sum(x * x for x in vec))


def _normalize(vec: list[float]) -> list[float]:
    """Return a unit-length copy of vec. Returns zeros if vec is the zero vector."""
    norm = _l2_norm(vec)
    if norm == 0.0:
        return [0.0] * len(vec)
    return [x / norm for x in vec]


# ── VectorService ─────────────────────────────────────────────────────────────

class VectorService:
    """Stateless helper — safe to instantiate once and reuse."""

    # ── Vector constructors ───────────────────────────────────────────────────

    def event_vector(self, vibes: list[str]) -> list[float]:
        """
        Build an 11-dim unit vector from an event's vibes list.

        Each dimension that matches a known vibe gets weight 1.0;
        the result is L2-normalised so multi-vibe events stay comparable.

        Unknown vibe strings are silently ignored.
        """
        vec = [0.0] * DIM
        for vibe in vibes:
            idx = VIBE_INDEX.get(vibe)
            if idx is not None:
                vec[idx] = 1.0
        return _normalize(vec)

    def user_vector(self, vibe_weights: dict[str, float]) -> list[float]:
        """
        Build an 11-dim unit vector from a {vibe: weight} dict.

        Weights come from onboarding swipes (or accumulated feedback).
        Negative weights are clamped to 0 before normalisation.
        Unknown vibe keys are silently ignored.
        """
        vec = [0.0] * DIM
        for vibe, weight in vibe_weights.items():
            idx = VIBE_INDEX.get(vibe)
            if idx is not None:
                vec[idx] = max(0.0, float(weight))
        return _normalize(vec)

    def zero_vector(self) -> list[float]:
        """Return an all-zeros vector (unset preference)."""
        return [0.0] * DIM

    # ── Similarity ────────────────────────────────────────────────────────────

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """
        Cosine similarity in [0, 1] between two pre-normalised vectors.

        Returns 0.0 if either vector is the zero vector.
        """
        if len(a) != DIM or len(b) != DIM:
            raise ValueError(f"Expected {DIM}-dim vectors, got {len(a)} and {len(b)}")
        dot = sum(a[i] * b[i] for i in range(DIM))
        norm_a = _l2_norm(a)
        norm_b = _l2_norm(b)
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    def rank_events(
        self,
        user_vec: list[float],
        event_vectors: list[tuple[int, list[float]]],
    ) -> list[tuple[int, float]]:
        """
        Rank (event_id, vector) pairs by cosine similarity to user_vec.

        Returns [(event_id, score), ...] sorted highest-first.
        """
        scored = [
            (eid, self.cosine_similarity(user_vec, ev))
            for eid, ev in event_vectors
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    # ── Group engine ──────────────────────────────────────────────────────────

    def group_centroid(self, vectors: list[list[float]]) -> list[float]:
        """
        Compute the mean (centroid) of a list of user vectors.

        The centroid is the mathematically optimal compromise for the group.
        Returns a normalised unit vector.
        """
        if not vectors:
            return self.zero_vector()
        centroid = [
            sum(v[i] for v in vectors) / len(vectors)
            for i in range(DIM)
        ]
        return _normalize(centroid)

    # ── Veto / feedback ───────────────────────────────────────────────────────

    def veto_nudge(
        self,
        user_vec: list[float],
        event_vec: list[float],
        alpha: float = DEFAULT_VETO_ALPHA,
    ) -> list[float]:
        """
        Nudge user_vec away from event_vec by alpha fraction.

        Formula:  new_vec = normalize(clamp(user_vec - alpha * event_vec, 0))

        The clamp keeps weights non-negative (a vibe can be
        deprioritised to zero but never "anti-preferred").
        """
        nudged = [
            max(0.0, user_vec[i] - alpha * event_vec[i])
            for i in range(DIM)
        ]
        return _normalize(nudged)

    def positive_nudge(
        self,
        user_vec: list[float],
        event_vec: list[float],
        alpha: float = DEFAULT_VETO_ALPHA,
    ) -> list[float]:
        """
        Nudge user_vec toward event_vec (for save/like feedback).

        Formula:  new_vec = normalize(user_vec + alpha * event_vec)
        """
        nudged = [
            user_vec[i] + alpha * event_vec[i]
            for i in range(DIM)
        ]
        return _normalize(nudged)

    # ── Introspection helpers ─────────────────────────────────────────────────

    def vector_to_weights(self, vec: list[float]) -> dict[str, float]:
        """Convert a raw vector back to a human-readable {vibe: weight} dict."""
        return {VIBES[i]: round(vec[i], 4) for i in range(DIM)}

    def top_vibes(self, vec: list[float], n: int = 3) -> list[str]:
        """Return the n highest-weighted vibes for a vector."""
        indexed = sorted(enumerate(vec), key=lambda x: x[1], reverse=True)
        return [VIBES[i] for i, _ in indexed[:n] if vec[i] > 0.0]


# ── Module-level singleton ────────────────────────────────────────────────────

_instance: VectorService | None = None


def get_vector_service() -> VectorService:
    """Return the shared VectorService singleton."""
    global _instance
    if _instance is None:
        _instance = VectorService()
    return _instance
