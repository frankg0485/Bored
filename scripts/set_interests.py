"""
Set a user's vibe weights (and optionally a free-text description).
If GEMINI_API_KEY is set, the text is categorised by Gemini first.

Usage:
    python scripts/set_interests.py u1 --vibes "Nightlife:0.9,Food & Drink:0.6,Social:0.5"
    python scripts/set_interests.py u1 --text "I love rooftop bars and live music"
    python scripts/set_interests.py u1 --vibes "Culture:0.8" --text "galleries and jazz"

Available vibes:
    Active & Outdoors, Chill & Study, Culture, Food & Drink,
    Fun & Games, Health, Nightlife, Professional, Shopping, Social, Travel
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts._app import get_app

from backend.services.plan_service import get_plan_service
from backend.services.vector_service import VIBES


def parse_vibes(raw: str) -> dict[str, float]:
    weights = {}
    for part in raw.split(","):
        part = part.strip()
        if ":" not in part:
            print(f"  Warning: skipping malformed vibe entry '{part}' (expected 'Name:value')")
            continue
        name, _, val = part.rpartition(":")
        name = name.strip()
        if name not in VIBES:
            print(f"  Warning: '{name}' is not a known vibe -- skipping")
            continue
        try:
            weights[name] = float(val.strip())
        except ValueError:
            print(f"  Warning: invalid weight for '{name}': '{val}' -- skipping")
    return weights


def main():
    parser = argparse.ArgumentParser(description="Set user vibe interests")
    parser.add_argument("user_id", help="User ID (e.g. u1)")
    parser.add_argument("--vibes", default="",
                        help='Comma-separated vibe:weight pairs, e.g. "Nightlife:0.9,Culture:0.5"')
    parser.add_argument("--text", default="",
                        help="Free-text description (Gemini categorises it if API key is set)")
    args = parser.parse_args()

    vibe_weights = parse_vibes(args.vibes) if args.vibes else None
    text = args.text.strip() or None

    if not vibe_weights and not text:
        print("Error: provide --vibes, --text, or both.")
        sys.exit(1)

    app = get_app()
    with app.app_context():
        service = get_plan_service()
        result = service.update_user_profile(
            user_id=args.user_id,
            text=text,
            tags=None,
            vibe_weights=vibe_weights,
        )

        print(f"\n{'='*60}")
        print(f"  USER INTERESTS  <-  {args.user_id}")
        print(f"{'='*60}")
        print(f"\n  user_id    : {result['user_id']}")

        if result.get("top_vibes"):
            print(f"  top vibes  : {', '.join(result['top_vibes'])}")

        if result.get("vibe_weights"):
            print(f"\n  vibe weights (stored):")
            for vibe, w in sorted(result["vibe_weights"].items(), key=lambda x: -x[1]):
                bar = "#" * int(w * 20)
                print(f"    {vibe:<22}  {w:.2f}  {bar}")

        if result.get("categories"):
            print(f"\n  categories (from text/Gemini): {', '.join(result['categories'])}")

        print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
