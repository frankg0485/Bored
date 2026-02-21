from __future__ import annotations

import argparse

from backend.app import create_app
from backend.pipeline.embed import build_event_index
from backend.pipeline.ingest import ingest_source


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest events from a JSON or CSV source")
    parser.add_argument("--source", required=True, help="Path to JSON or CSV source")
    parser.add_argument("--source-name", default="manual", help="Source label stored on rows")
    parser.add_argument("--build-index", action="store_true", help="Build vector index after ingestion")
    parser.add_argument(
        "--enable-gemini",
        action="store_true",
        help="Enable optional Gemini enrichment hook (currently a stub).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = create_app()

    with app.app_context():
        stats = ingest_source(
            source_path=args.source,
            source_name=args.source_name,
            enable_gemini=bool(args.enable_gemini or app.config.get("ENABLE_GEMINI", False)),
        )
        print(f"Ingest complete: {stats}")

        if args.build_index:
            index_stats = build_event_index()
            print(f"Index complete: {index_stats}")


if __name__ == "__main__":
    main()
