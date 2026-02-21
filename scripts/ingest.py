"""
Ingest events from a JSON file, build the vibe vector index,
and print a summary of what was stored.

Usage:
    python scripts/ingest.py sample_data/events.json
    python scripts/ingest.py sample_data/events.json --source-name my_source
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.pipeline.embed import build_event_index
from backend.pipeline.ingest import ingest_source
from backend.db.models import Event
from backend.extensions import db


def main():
    parser = argparse.ArgumentParser(description="Ingest events and build vibe index")
    parser.add_argument("source", help="Path to events JSON file")
    parser.add_argument("--source-name", default="sample", help="Label for this source")
    args = parser.parse_args()

    source_path = str(Path(args.source).resolve())
    app = get_app()

    with app.app_context():
        print(f"\n{'='*60}")
        print(f"  INGEST  <-  {source_path}")
        print(f"{'='*60}")

        stats = ingest_source(source_path=source_path, source_name=args.source_name)
        print(f"\n  Inserted : {stats.get('inserted', 0)}")
        print(f"  Updated  : {stats.get('updated', 0)}")
        print(f"  Skipped  : {stats.get('skipped', 0)}")

        print(f"\n{'-'*60}")
        print("  BUILDING VIBE INDEX")
        print(f"{'-'*60}")
        idx = build_event_index()
        print(f"  Indexed  : {idx['indexed']} events  (11-dim vibe vectors)\n")

        # Show the ingested events
        events = db.session.query(Event).order_by(Event.id.desc()).limit(20).all()
        print(f"{'-'*60}")
        print(f"  LATEST {len(events)} EVENTS IN DB")
        print(f"{'-'*60}")
        for ev in reversed(events):
            vibes_str = ", ".join(ev.vibes or []) or "(no vibes)"
            cats_str  = ", ".join(ev.categories or []) or "(none)"
            print(f"\n  [{ev.id}] {ev.title}")
            print(f"       start      : {ev.start_local}")
            print(f"       vibes      : {vibes_str}")
            print(f"       categories : {cats_str}")
            if ev.parent_category:
                print(f"       parent cat : {ev.parent_category}")

        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
