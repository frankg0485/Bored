from __future__ import annotations

from backend.services.embedding_service import extract_interest_profile


def test_art_does_not_match_startup_substring() -> None:
    profile = extract_interest_profile("startup demo for founders", explicit_tags=[])

    assert "tech" in profile.tags
    assert "art" not in profile.tags


def test_word_boundary_still_matches_real_art_terms() -> None:
    profile = extract_interest_profile("art gallery and jazz concert", explicit_tags=[])

    assert "art" in profile.tags
    assert "music" in profile.tags
