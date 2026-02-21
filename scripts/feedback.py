"""
Record a save / like / ignore action for a user on an event.

Usage:
    python scripts/feedback.py u1 3 save
    python scripts/feedback.py u1 3 ignore
    python scripts/feedback.py u1 3 like
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.db.models import Event, Feedback, UserProfile
from backend.extensions import db
from backend.services.plan_service import get_plan_service

ALLOWED = {"save", "like", "ignore"}


def main():
    parser = argparse.ArgumentParser(description="Record user feedback on an event")
    parser.add_argument("user_id",  help="User ID")
    parser.add_argument("event_id", type=int, help="Event ID")
    parser.add_argument("action",   choices=sorted(ALLOWED), help="Feedback action")
    args = parser.parse_args()

    app = get_app()
    with app.app_context():
        event = db.session.get(Event, args.event_id)
        if event is None:
            print(f"Error: event {args.event_id} not found.")
            sys.exit(1)

        profile = db.session.query(UserProfile).filter_by(user_id=args.user_id).one_or_none()
        if profile is None:
            get_plan_service().update_user_profile(user_id=args.user_id, text=None, tags=[])
            profile = db.session.query(UserProfile).filter_by(user_id=args.user_id).one()

        if args.action in {"save", "like"}:
            saved = set(profile.saved_event_ids or [])
            saved.add(args.event_id)
            profile.saved_event_ids = sorted(saved)

        if args.action == "ignore":
            ignored = set(profile.ignored_event_ids or [])
            ignored.add(args.event_id)
            profile.ignored_event_ids = sorted(ignored)

        db.session.add(Feedback(user_id=args.user_id, event_id=args.event_id, action=args.action))
        db.session.commit()

        print(f"\n{'='*60}")
        print(f"  FEEDBACK  <-  {args.user_id}  {args.action.upper()}  event {args.event_id}")
        print(f"{'='*60}")
        print(f"\n  event   : [{event.id}] {event.title}")
        print(f"  action  : {args.action}")
        if args.action in {"save", "like"}:
            print(f"  saved   : {profile.saved_event_ids}")
        if args.action == "ignore":
            print(f"  ignored : {profile.ignored_event_ids}")
        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
