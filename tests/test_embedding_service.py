from __future__ import annotations

from backend.services.embedding_service import InterestProfile, extract_interest_profile


def test_extract_returns_interest_profile() -> None:
    """extract_interest_profile returns an InterestProfile with cleaned text."""
    profile = extract_interest_profile(
        text="  Startup DEMO for Founders  ",
        explicit_categories=[],
        available_categories=["Tech", "Business", "Art"],
    )
    assert isinstance(profile, InterestProfile)
    assert profile.cleaned_text == "startup demo for founders"


def test_explicit_categories_passed_through() -> None:
    """Explicit categories are included in the profile when no API key is set."""
    profile = extract_interest_profile(
        text="anything",
        explicit_categories=["Art", "Music"],
        available_categories=["Art", "Music", "Tech"],
    )
    assert "Art" in profile.categories
    assert "Music" in profile.categories


def test_empty_text_returns_empty_cleaned() -> None:
    profile = extract_interest_profile(
        text=None,
        explicit_categories=[],
        available_categories=["Tech"],
    )
    assert profile.cleaned_text == ""
    assert profile.categories == []


def test_categories_attribute_exists() -> None:
    """InterestProfile exposes .categories (renamed from old .tags)."""
    profile = extract_interest_profile(
        text="jazz concert",
        explicit_categories=["Music"],
        available_categories=["Music", "Art"],
    )
    assert hasattr(profile, "categories")
