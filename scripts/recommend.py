"""
Get the single best event for a user (the "I'm Bored" button).

Usage:
    python scripts/recommend.py u1
    python scripts/recommend.py u1 --lat 33.749 --lng -84.388 --radius-km 25
    python scripts/recommend.py u1 --exclude 3,7
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.services.recommend_service import get_recommend_service


def main():
    parser = argparse.ArgumentParser(description="Get one best-match event (I'm Bored)")
    parser.add_argument("user_id", help="User ID")
    parser.add_argument("--lat",       type=float, help="Your latitude")
    parser.add_argument("--lng",       type=float, help="Your longitude")
    parser.add_argument("--radius-km", type=float, default=50.0, help="Search radius in km (default 50)")
    parser.add_argument("--exclude",   default="", help="Comma-separated event IDs to exclude")
    args = parser.parse_args()

    if (args.lat is None) != (args.lng is None):
        print("Error: --lat and --lng must both be provided or both omitted.")
        sys.exit(1)

    exclude_ids = [int(x) for x in args.exclude.split(",") if x.strip()]

    app = get_app()
    with app.app_context():
        service = get_recommend_service()
        result = service.recommend(
            user_id=args.user_id,
            lat=args.lat,
            lng=args.lng,
            radius_km=args.radius_km,
            exclude_event_ids=exclude_ids or None,
        )

        print(f"\n{'='*60}")
        print(f"  RECOMMEND  <-  {args.user_id}")
        print(f"{'='*60}")
        print(f"\n  top vibes       : {', '.join(result.get('top_vibes') or ['(none)'])}")
        print(f"  location filter : {result['location_filtered']}")

        decision = result.get("decision")
        if not decision:
            print(f"\n  [--]  {result.get('message', 'No events found.')}")
        else:
            ev = decision["event"]
            print(f"\n  [OK]  DECISION")
            print(f"     event_id    : {decision['event_id']}")
            print(f"     title       : {ev['title']}")
            print(f"     score       : {decision['score']}")
            if decision.get("distance_km") is not None:
                print(f"     distance    : {decision['distance_km']} km")
            print(f"     vibes       : {', '.join(ev.get('vibes') or []) or '(none)'}")
            print(f"     vibe match  : {', '.join(decision.get('vibe_match') or []) or '(none)'}")
            print(f"     start       : {ev.get('start_local', '--')}")
            if ev.get("description"):
                print(f"     description : {ev['description'][:120]}")

        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
