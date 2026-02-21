#!/usr/bin/env python3
"""
Filter events to keep only essential fields
Reads atlanta_events_old.json and outputs filtered events
"""

import json
import sys
from pathlib import Path


def filter_event_fields(event: dict) -> dict:
    """
    Filter event to keep only:
    - title
    - description
    - start_local
    - end_local
    - location
    - geo

    Args:
        event: Full event dictionary from PredictHQ

    Returns:
        Filtered event dictionary
    """
    return {
        "title": event.get("title"),
        "description": event.get("description"),
        "start_local": event.get("start_local"),
        "end_local": event.get("end_local"),
        "location": event.get("location"),
        "geo": event.get("geo")
    }


def filter_events_file(input_file: str, output_file: str):
    """
    Read events JSON, filter fields, and save to new file

    Args:
        input_file: Path to input JSON file
        output_file: Path to output JSON file
    """
    print(f"Reading events from: {input_file}")

    # Load input file
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: File not found: {input_file}")
        return
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in {input_file}: {e}")
        return

    # Extract events
    events = data.get("events", [])
    if not events:
        print("ERROR: No events found in file")
        return

    print(f"Found {len(events)} events")

    # Filter events
    print("Filtering event fields...")
    filtered_events = [filter_event_fields(event) for event in events]

    # Create output structure
    output_data = {
        "metadata": {
            "total_events": len(filtered_events),
            "source_file": input_file,
            "fields": ["title", "description", "start_local", "end_local", "location", "geo"]
        },
        "events": filtered_events
    }

    # Save to output file
    print(f"Saving filtered events to: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"Done! Filtered {len(filtered_events)} events")
    print(f"Output file: {output_file}")

    # Show sample
    if filtered_events:
        print("\nSample filtered event:")
        print("-" * 80)
        sample = filtered_events[0]
        print(f"Title: {sample.get('title')}")
        print(f"Start: {sample.get('start_local')}")
        print(f"End: {sample.get('end_local')}")
        if sample.get('description'):
            desc = sample['description']
            print(f"Description: {desc[:100]}..." if len(desc) > 100 else f"Description: {desc}")


def main():
    if len(sys.argv) <= 2:
        print("specify input and output files")
        return

    if len(sys.argv) > 1:
        input_file = Path(sys.argv[1])
    if len(sys.argv) > 2:
        output_file = Path(sys.argv[2])

    print("=" * 80)
    print("Event Field Filter")
    print("=" * 80)
    print()

    filter_events_file(str(input_file), str(output_file))

    print()
    print("=" * 80)


if __name__ == "__main__":
    main()
