from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib


@dataclass
class EventRecord:
    title: str
    start_time: datetime

    description: str | None = None
    end_time: datetime | None = None

    venue_name: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None

    lat: float | None = None
    lng: float | None = None

    price_min: float | None = None
    price_max: float | None = None
    currency: str = "USD"

    category: str | None = None
    tags: list[str] = field(default_factory=list)

    external_id: str | None = None
    source: str | None = None

    def canonical_hash(self) -> str:
        base = "|".join(
            [
                (self.title or "").strip().lower(),
                self.start_time.isoformat(),
                (self.venue_name or "").strip().lower(),
            ]
        )
        return hashlib.sha256(base.encode("utf-8")).hexdigest()
