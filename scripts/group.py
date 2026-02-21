"""
Get the single best event for a group (centroid of all members' vibe vectors).

Usage:
    python scripts/group.py u1 u2 u3
    python scripts/group.py u1 u2 --lat 33.749 --lng -84.388 --radius-km 20
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.services.recommend_service import get_recommend_service


def main():
    parser = argparse.ArgumentParser(description="Group event decision (centroid vibe match)")
    parser.add_argument("user_ids", nargs="+", help="Two or more user IDs")
    parser.add_argument("--lat",       type=float, help="Group location latitude")
    parser.add_argument("--lng",       type=float, help="Group location longitude")
    parser.add_argument("--radius-km", type=float, default=50.0)
    parser.add_argument("--exclude",   default="", help="Comma-separated event IDs to exclude")
    args = parser.parse_args()

    if len(args.user_ids) < 2:
        print("Error: provide at least 2 user IDs.")
        sys.exit(1)

    if (args.lat is None) != (args.lng is None):
        print("Error: --lat and --lng must both be provided or both omitted.")
        sys.exit(1)

    exclude_ids = [int(x) for x in args.exclude.split(",") if x.strip()]

    app = get_app()
    with app.app_context():
        service = get_recommend_service()
        result = service.recommend_for_group(
            user_ids=args.user_ids,
            lat=args.lat,
            lng=args.lng,
            radius_km=args.radius_km,
            exclude_event_ids=exclude_ids or None,
        )

        print(f"\n{'='*60}")
        print(f"  GROUP DECIDE  <-  {', '.join(result['user_ids'])}")
        print(f"{'='*60}")
        print(f"\n  group top vibes : {', '.join(result.get('centroid_top_vibes') or ['(none)'])}")
        print(f"  location filter : {result['location_filtered']}")

        puv = result.get("per_user_top_vibes") or {}
        if puv:
            print(f"\n  per-member top vibes:")
            for uid, vibes in puv.items():
                print(f"    {uid:<12} {', '.join(vibes) if vibes else '(no profile)'}")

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
