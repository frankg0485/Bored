#!/usr/bin/env python3
"""
Database migration script to drop old tables and recreate with new schema
WARNING: This will DELETE ALL DATA in the events table!
"""

import sys

from backend.app import create_app
from backend.extensions import db


def main():
    print("=" * 80)
    print("Database Migration Script")
    print("=" * 80)
    print()
    print("WARNING: This will DROP all existing tables and recreate them.")
    print("ALL DATA WILL BE LOST!")
    print()

    if "--yes" not in sys.argv and "-y" not in sys.argv:
        response = input("Are you sure you want to continue? (yes/no): ")
        if response.lower() != "yes":
            print("Migration cancelled.")
            return

    app = create_app()

    with app.app_context():
        print("\nDropping all tables...")
        db.drop_all()
        print("✓ Tables dropped")

        print("\nCreating new tables with updated schema...")
        db.create_all()
        print("✓ Tables created")

        print("\nMigration complete!")
        print()
        print("New Event schema:")
        print("  - title (string)")
        print("  - description (text)")
        print("  - start_local (string)")
        print("  - end_local (string)")
        print("  - lat (float)")
        print("  - lng (float)")
        print("  - categories (JSON array)")
        print()


if __name__ == "__main__":
    main()
