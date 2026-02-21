"""
Veto an event: nudge the user's vibe weights away from it and permanently exclude it.

Usage:
    python scripts/veto.py u1 3
    python scripts/veto.py u1 3 --alpha 0.5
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
from backend.services.vector_service import get_vector_service

DEFAULT_ALPHA = 0.20


def main():
    parser = argparse.ArgumentParser(description="Veto an event for a user")
    parser.add_argument("user_id",  help="User ID")
    parser.add_argument("event_id", type=int, help="Event ID to veto")
    parser.add_argument("--alpha",  type=float, default=DEFAULT_ALPHA,
                        help=f"Penalty strength 0–1 (default {DEFAULT_ALPHA})")
    args = parser.parse_args()

    if not (0.0 < args.alpha <= 1.0):
        print("Error: --alpha must be in the range (0, 1]")
        sys.exit(1)

    app = get_app()
    with app.app_context():
        event = db.session.get(Event, args.event_id)
        if event is None:
            print(f"Error: event {args.event_id} not found in database.")
            sys.exit(1)

        profile = db.session.query(UserProfile).filter_by(user_id=args.user_id).one_or_none()
        if profile is None:
            service = get_plan_service()
            service.update_user_profile(user_id=args.user_id, text=None, tags=[])
            profile = db.session.query(UserProfile).filter_by(user_id=args.user_id).one()

        vs = get_vector_service()
        event_vibes = event.vibes or []
        vibe_penalty = []

        weights_before = dict(profile.vibe_weights or {})

        if profile.vibe_weights:
            weights = dict(profile.vibe_weights)
            for vibe in event_vibes:
                if vibe in weights and weights[vibe] > 0.0:
                    weights[vibe] = max(0.0, weights[vibe] * (1.0 - args.alpha))
                    vibe_penalty.append(vibe)
            profile.vibe_weights = weights
            profile.embedding = vs.user_vector(weights)
        else:
            user_vec  = list(profile.embedding) if profile.embedding else vs.zero_vector()
            event_vec = vs.event_vector(event_vibes)
            profile.embedding = vs.veto_nudge(user_vec, event_vec, alpha=args.alpha)
            vibe_penalty = [v for v in event_vibes if v]

        ignored = set(profile.ignored_event_ids or [])
        ignored.add(args.event_id)
        profile.ignored_event_ids = sorted(ignored)

        db.session.add(Feedback(user_id=args.user_id, event_id=args.event_id, action="veto"))
        db.session.commit()

        top_vibes = vs.top_vibes(profile.embedding, n=3) if profile.embedding else []

        print(f"\n{'='*60}")
        print(f"  VETO  <-  {args.user_id}  ×  event {args.event_id} ({event.title})")
        print(f"{'='*60}")
        print(f"\n  alpha       : {args.alpha}")
        print(f"  penalised   : {', '.join(vibe_penalty) if vibe_penalty else '(nothing -- no matching vibes)'}")
        print(f"  top vibes   : {', '.join(top_vibes) if top_vibes else '(none)'}")
        print(f"  event added to ignored list")

        if vibe_penalty and weights_before:
            print(f"\n  vibe weight changes:")
            for vibe in vibe_penalty:
                before = weights_before.get(vibe, 0.0)
                after  = (profile.vibe_weights or {}).get(vibe, 0.0)
                print(f"    {vibe:<22}  {before:.3f} -> {after:.3f}  (-{before - after:.3f})")

        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
