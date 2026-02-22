#!/usr/bin/env python3
"""
seed_db.py – One-command database seeder.

Drops & recreates tables, ingests all categorized data files,
then builds the Qdrant vector index.

Usage (inside Docker):
    docker compose exec backend python seed_db.py

Usage (local dev):
    python seed_db.py
"""
from __future__ import annotations

import glob
import os

from backend.app import create_app
from backend.extensions import db
from backend.pipeline.embed import build_event_index
from backend.pipeline.ingest import ingest_source


# (glob pattern, source_name) — order matters if you want priority dedup
DATA_SOURCES: list[tuple[str, str]] = [
    ("api/atlanta_google_places_*_categorized.json", "google_places"),
    ("api/atlanta_events_filtered_categorized*.json", "predicthq"),
]


def main() -> None:
    app = create_app()

    with app.app_context():
        # 1. Reset tables
        print("=" * 60)
        print("Dropping all tables …")
        db.drop_all()
        print("Creating tables …")
        db.create_all()
        print("✓ Schema ready\n")

        # 2. Delete old Qdrant collection so it's recreated with the right dim
        try:
            from flask import current_app
            vs = current_app.extensions.get("vector_store")
            if vs and hasattr(vs, "client"):
                try:
                    vs.client.delete_collection(vs.collection_name)
                except Exception:
                    pass  # collection may not exist yet
                vs._ensure_collection()
                print("✓ Vector collection recreated\n")
            else:
                print("  (no vector store configured)\n")
        except Exception as e:
            print(f"  (vector reset skipped: {e})\n")

        # 3. Ingest every matching data file
        total = {"inserted": 0, "updated": 0, "skipped": 0}
        for pattern, source_name in DATA_SOURCES:
            files = sorted(glob.glob(pattern))
            for filepath in files:
                print(f"Ingesting {filepath}  (source={source_name})")
                stats = ingest_source(filepath, source_name=source_name)
                for k in total:
                    total[k] += stats.get(k, 0)
                print(f"  → {stats}")

        print(f"\nIngest totals: {total}")

        # 4. Build vector index
        print("\nBuilding vector index …")
        dim = int(app.config.get("EMBEDDING_DIM", 64))
        print(f"  EMBEDDING_DIM = {dim}")
        idx = build_event_index()
        print(f"✓ Indexed {idx.get('indexed', 0)} events")

        print("\n" + "=" * 60)
        print("Done! Database is ready.")


if __name__ == "__main__":
    main()
