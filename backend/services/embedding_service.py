from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import re
from typing import Iterable

from backend.db.models import Event


DEFAULT_TAG_HINTS: dict[str, tuple[str, ...]] = {
    "music": ("music", "concert", "live", "band", "dj", "jazz", "rock", "hip hop"),
    "art": ("art", "gallery", "museum", "exhibit", "painting"),
    "food": ("food", "dinner", "restaurant", "tasting", "brunch", "wine"),
    "sports": ("sports", "game", "match", "fitness", "run", "soccer", "basketball"),
    "tech": ("tech", "startup", "ai", "coding", "developer", "hackathon"),
    "comedy": ("comedy", "standup", "improv"),
    "outdoors": ("hike", "trail", "outdoor", "camp", "park"),
    "networking": ("network", "meetup", "mixer", "professional"),
    "wellness": ("wellness", "yoga", "meditation", "mindfulness", "health"),
}


@dataclass
class InterestProfile:
    cleaned_text: str
    tags: list[str]


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip().lower()


def _extract_tags_from_text(cleaned_text: str) -> list[str]:
    tags: list[str] = []
    for tag, hints in DEFAULT_TAG_HINTS.items():
        if any(_contains_hint(cleaned_text, hint) for hint in hints):
            tags.append(tag)
    return tags


def _contains_hint(cleaned_text: str, hint: str) -> bool:
    normalized_hint = hint.strip().lower()
    if not normalized_hint:
        return False

    escaped = re.escape(normalized_hint).replace(r"\ ", r"\s+")
    pattern = rf"(?<!\w){escaped}(?!\w)"
    return re.search(pattern, cleaned_text) is not None


def extract_interest_profile(
    text: str | None,
    explicit_tags: Iterable[str] | None,
    enable_gemini: bool = False,
) -> InterestProfile:
    # Gemini integration is intentionally optional for MVP.
    # We keep deterministic local tagging so tests and local runs stay stable.
    cleaned_text = clean_text(text)
    tag_set = {t.strip().lower() for t in explicit_tags or [] if t and t.strip()}
    for inferred in _extract_tags_from_text(cleaned_text):
        tag_set.add(inferred)

    tags = sorted(tag_set)

    if enable_gemini:
        # Stub hook for future Gemini classification/tagging integration.
        # Keep deterministic behavior for now.
        pass

    return InterestProfile(cleaned_text=cleaned_text, tags=tags)


def deterministic_embedding(text: str, dim: int) -> list[float]:
    payload = clean_text(text)
    if not payload:
        payload = "empty"

    values: list[float] = []
    counter = 0
    while len(values) < dim:
        digest = hashlib.sha256(f"{payload}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(digest), 4):
            chunk = digest[i : i + 4]
            if len(chunk) < 4:
                continue
            raw = int.from_bytes(chunk, byteorder="big", signed=False)
            values.append((raw / 0xFFFFFFFF) * 2.0 - 1.0)
            if len(values) == dim:
                break
        counter += 1

    norm = math.sqrt(sum(v * v for v in values))
    if norm == 0.0:
        return [0.0] * dim
    return [v / norm for v in values]


def build_event_text(event: Event) -> str:
    parts = [
        event.title or "",
        event.description or "",
        event.category or "",
        " ".join(event.tags or []),
        event.venue_name or "",
        event.city or "",
        event.state or "",
    ]
    return clean_text("\n".join(parts))
