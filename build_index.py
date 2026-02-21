from __future__ import annotations

import argparse

from backend.app import create_app
from backend.pipeline.embed import build_event_index


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build event vector index")
    parser.add_argument(
        "--event-id",
        action="append",
        type=int,
        dest="event_ids",
        help="Optional event id (repeat flag for multiple IDs)",
    )
    parser.add_argument("--upcoming-only", action="store_true", help="Index only upcoming events")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = create_app()

    with app.app_context():
        stats = build_event_index(event_ids=args.event_ids, upcoming_only=args.upcoming_only)
        print(f"Index complete: {stats}")


if __name__ == "__main__":
    main()
