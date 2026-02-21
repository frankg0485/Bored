#!/usr/bin/env python3
"""
Fetch all events in Atlanta and save to JSON
"""

import json
import time
import os
from datetime import datetime, timedelta
from predicthq_api import PredictHQClient


def load_existing_events(filename):
    """
    Load existing events from JSON file if it exists

    Args:
        filename: Path to JSON file

    Returns:
        Tuple of (list of events, set of event IDs)
    """
    if not os.path.exists(filename):
        return [], set()

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)

        existing_events = data.get("events", [])
        existing_ids = {event.get("id") for event in existing_events if event.get("id")}

        print(f"Found existing file: {filename}")
        print(f"Existing events: {len(existing_events)}")
        print(f"Unique IDs: {len(existing_ids)}")
        print()

        return existing_events, existing_ids

    except Exception as e:
        print(f"Warning: Could not load existing file: {e}")
        print("Starting fresh...")
        print()
        return [], set()


def fetch_all_events(client, place_id, start_date=None, end_date=None,
                     category=None, max_pages=100, existing_event_ids=None):
    """
    Fetch all events with pagination and deduplication

    Args:
        client: PredictHQClient instance
        place_id: Place ID for location
        start_date: Start date (ISO format)
        end_date: End date (ISO format)
        category: List of categories
        max_pages: Maximum pages to fetch (Trial plan: max 100 pages)
        existing_event_ids: Set of event IDs already in file (to skip)

    Returns:
        List of unique events (deduplicated by event ID)
    """
    all_events = []
    # Initialize with existing event IDs to prevent duplicates with saved file
    seen_event_ids = existing_event_ids.copy() if existing_event_ids else set()
    initial_count = len(seen_event_ids)
    page = 0
    limit = 50  # Trial plan max: 50 per page
    total_count = None
    duplicates_skipped = 0

    print(f"Fetching events from PredictHQ...")
    print(f"Place ID: {place_id}")
    print(f"Date Range: {start_date} to {end_date}")
    print(f"Categories: {category if category else 'All'}")
    print("-" * 80)

    while page < max_pages:
        offset = page * limit

        try:
            # Fetch events
            results = client.search_events(
                place_id=place_id,
                start_date=start_date,
                end_date=end_date,
                category=category,
                limit=limit,
                offset=offset
            )

            events = results.get("results", [])
            count = results.get("count", 0)

            # Set total count on first page
            if total_count is None:
                total_count = count
                print(f"Total events found: {total_count}")
                print(f"Fetching up to {min(max_pages * limit, total_count)} events...")
                print()

            if not events:
                print("No more events to fetch.")
                break

            # Deduplicate by event ID
            for event in events:
                event_id = event.get("id")
                if event_id and event_id not in seen_event_ids:
                    seen_event_ids.add(event_id)
                    all_events.append(event)
                elif event_id:
                    duplicates_skipped += 1

            page += 1

            fetched = len(all_events)
            progress_pct = (fetched / min(total_count, max_pages * limit)) * 100 if total_count > 0 else 0
            dup_info = f" | Duplicates skipped: {duplicates_skipped}" if duplicates_skipped > 0 else ""
            print(f"Page {page}/{max_pages} | Unique events: {fetched}/{min(total_count, max_pages * limit)} ({progress_pct:.1f}%){dup_info}")

            # Check if we've fetched all available events
            if fetched >= total_count:
                print("All events fetched!")
                break

            # Rate limiting: 200 requests/minute = ~3 requests/second
            # Sleep for 0.35 seconds to be safe (ensures we stay under 200/min)
            if page < max_pages and fetched < total_count:
                time.sleep(0.35)

        except Exception as e:
            print(f"Error on page {page}: {e}")
            break

    print("-" * 80)
    print(f"New events fetched: {len(all_events)}")
    if duplicates_skipped > 0:
        print(f"Duplicates skipped (including {initial_count} from existing file): {duplicates_skipped}")
    elif initial_count > 0:
        print(f"Events skipped (already in file): {initial_count}")
    return all_events


def save_events_to_json(events, filename="atlanta_events.json"):
    """
    Save events to JSON file with deduplication verification

    Args:
        events: List of event dictionaries
        filename: Output filename
    """
    # Extra safety: deduplicate one more time by event ID
    seen_ids = set()
    unique_events = []
    final_duplicates = 0

    for event in events:
        event_id = event.get("id")
        if event_id and event_id not in seen_ids:
            seen_ids.add(event_id)
            unique_events.append(event)
        elif event_id:
            final_duplicates += 1

    if final_duplicates > 0:
        print(f"Warning: Removed {final_duplicates} duplicate(s) during final save check")

    output = {
        "metadata": {
            "total_events": len(unique_events),
            "fetched_at": datetime.now().isoformat(),
            "source": "PredictHQ API",
            "unique_event_ids": len(seen_ids)
        },
        "events": unique_events
    }

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Events saved to {filename}")
    print(f"Unique events in file: {len(unique_events)}")
    print(f"File size: {len(json.dumps(output)) / 1024 / 1024:.2f} MB")


def main():
    print("=" * 80)
    print("Atlanta Events Fetcher")
    print("=" * 80)
    print()

    # Initialize client
    client = PredictHQClient()

    # Define output filename
    today = datetime.now()
    filename = f"atlanta_events_{today.strftime('%Y%m%d')}.json"

    # Step 0: Load existing events from file (if it exists)
    print("Step 0: Checking for existing events file...")
    existing_events, existing_ids = load_existing_events(filename)

    # Step 1: Find Atlanta's place ID
    print("Step 1: Finding Atlanta place ID...")
    places = client.search_places("Atlanta")

    if not places.get("results"):
        print("Error: Could not find Atlanta")
        return

    atlanta = places["results"][0]
    place_id = atlanta.get("id")
    place_name = atlanta.get("name")

    print(f"Found: {place_name} (ID: {place_id})")
    print()

    # Step 2: Set date range
    # Default: next 3 days from today
    start_date = today.strftime("%Y-%m-%d")
    end_date = (today + timedelta(days=3)).strftime("%Y-%m-%d")

    print(f"Step 2: Setting date range...")
    print(f"Start: {start_date}")
    print(f"End: {end_date}")
    print()

    # Step 3: Choose categories (optional - remove to get ALL categories)
    # Common categories: concerts, sports, festivals, conferences, performing-arts, community
    categories = None  # Set to None to get ALL events, or specify like ["concerts", "sports"]

    print(f"Step 3: Categories filter...")
    if categories:
        print(f"Categories: {', '.join(categories)}")
    else:
        print("Categories: ALL (no filter)")
    print()

    # Step 4: Fetch all events (skipping ones already in file)
    print("Step 4: Fetching events...")
    print()

    new_events = fetch_all_events(
        client=client,
        place_id=place_id,
        start_date=start_date,
        end_date=end_date,
        category=categories,
        max_pages=100,  # Trial plan limit
        existing_event_ids=existing_ids
    )

    # Merge existing events with new events
    all_events = existing_events + new_events

    if not all_events:
        print("No events found.")
        return

    print()

    # Step 5: Save to JSON
    print("Step 5: Saving to JSON...")
    save_events_to_json(all_events, filename)

    print()
    print("=" * 80)
    print("Summary")
    print("=" * 80)
    print(f"Location: {place_name}")
    print(f"Date Range: {start_date} to {end_date}")
    print(f"Existing Events: {len(existing_events)}")
    print(f"New Events: {len(new_events)}")
    print(f"Total Events in File: {len(all_events)}")
    print(f"Output File: {filename}")
    print()

    # Show sample event (from new events if available, otherwise existing)
    sample_events = new_events if new_events else existing_events
    if sample_events:
        print("Sample Event (newest):")
        print("-" * 80)
        sample = sample_events[0]
        print(f"Title: {sample.get('title')}")
        print(f"Category: {sample.get('category')}")
        print(f"Start: {sample.get('start')}")
        print(f"PHQ Rank: {sample.get('rank')}")
        if sample.get('description'):
            desc = sample.get('description')
            print(f"Description: {desc[:150]}..." if len(desc) > 150 else f"Description: {desc}")

    print()
    print("Done! ✓")


if __name__ == "__main__":
    main()
