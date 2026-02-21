"""
Get a ranked list of upcoming events for a user.

Usage:
    python scripts/plan.py u1
    python scripts/plan.py u1 --k 10 --days-ahead 30
    python scripts/plan.py u1 --text "outdoor hike this weekend" --k 3
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.services.plan_service import PlanRequest, get_plan_service


def main():
    parser = argparse.ArgumentParser(description="Get ranked event plan for a user")
    parser.add_argument("user_id",     help="User ID")
    parser.add_argument("--k",         type=int, default=5,    help="Number of results (default 5)")
    parser.add_argument("--days-ahead",type=int, default=3650, help="Look-ahead window in days (default 3650)")
    parser.add_argument("--text",      default="",  help="Optional interest text override")
    parser.add_argument("--exclude",   default="",  help="Comma-separated event IDs to exclude")
    args = parser.parse_args()

    exclude_ids = [int(x) for x in args.exclude.split(",") if x.strip()]

    app = get_app()
    with app.app_context():
        service = get_plan_service()
        req = PlanRequest(
            user_id=args.user_id,
            text=args.text.strip() or None,
            k=args.k,
            days_ahead=args.days_ahead,
            exclude_event_ids=exclude_ids or None,
        )
        result = service.plan(req)

        print(f"\n{'='*60}")
        print(f"  PLAN  <-  {args.user_id}  (top {result['k']}, {args.days_ahead}d window)")
        print(f"{'='*60}")

        results = result.get("results") or []
        if not results:
            print("\n  No events found. Try ingesting data first:\n"
                  "    python scripts/ingest.py sample_data/events.json\n")
        else:
            for i, r in enumerate(results, 1):
                ev = r["event"]
                vibes_str = ", ".join(ev.get("vibes") or []) or "(no vibes)"
                why_str   = " · ".join(r.get("why") or [])
                print(f"\n  {i}.  [{r['event_id']}] {ev['title']}")
                print(f"       score  : {r['score']}")
                print(f"       why    : {why_str}")
                print(f"       vibes  : {vibes_str}")
                print(f"       start  : {ev.get('start_local', '--')}")
                if ev.get("description"):
                    print(f"       desc   : {ev['description'][:100]}")

        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
