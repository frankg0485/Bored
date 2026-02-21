from __future__ import annotations

from dataclasses import dataclass, field
import hashlib


@dataclass
class EventRecord:
    """Simplified event record matching filtered JSON format"""
    title: str
    start_local: str  # ISO format string, e.g., "2026-02-23T18:00:00"

    description: str | None = None
    end_local: str | None = None  # ISO format string

    lat: float | None = None
    lng: float | None = None

    # Legacy flat categories (backward compat with old data)
    categories: list[str] = field(default_factory=list)

    # Vibe taxonomy fields (from categorize_events.py v3 output)
    vibes: list[str] = field(default_factory=list)
    parent_category: str | None = None

    external_id: str | None = None
    source: str | None = None

    def canonical_hash(self) -> str:
        """Generate hash for deduplication based on title and start time"""
        base = "|".join(
            [
                (self.title or "").strip().lower(),
                (self.start_local or "").strip(),
            ]
        )
        return hashlib.sha256(base.encode("utf-8")).hexdigest()
