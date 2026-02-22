#!/usr/bin/env python3
"""
Fetch all events/places in Atlanta and save to JSON
Supports both PredictHQ (events) and Google Places (places)
"""

import argparse
import json
import time
import os
from datetime import datetime, timedelta, timezone
from predicthq_api import PredictHQClient
from google_places_api import GooglePlacesClient


def load_existing_events(filename):
    """
    Load existing events from JSON file if it exists

    Args:
        filename: Path to JSON file

    Returns:
        Tuple of (list of events, set of event IDs or titles)
    """
    if not os.path.exists(filename):
        return [], set()

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)

        existing_events = data.get("events", data.get("places", []))
        # For events, use ID; for places (which don't have ID), use title
        existing_ids = {event.get("id") or event.get("title") for event in existing_events if event.get("id") or event.get("title")}

        print(f"Found existing file: {filename}")
        print(f"Existing items: {len(existing_events)}")
        print(f"Unique identifiers: {len(existing_ids)}")
        print()

        return existing_events, existing_ids

    except Exception as e:
        print(f"Warning: Could not load existing file: {e}")
        print("Starting fresh...")
        print()
        return [], set()


def fetch_all_predicthq_events(client, place_id, start_date=None, end_date=None,
                                category=None, max_pages=100, existing_event_ids=None):
    """
    Fetch all events from PredictHQ with pagination and deduplication

    Args:
        client: PredictHQClient instance
        place_id: Place ID for location
        start_date: Start date (ISO format)
        end_date: End date (ISO format)
        category: List of categories
        max_pages: Maximum pages to fetch
        existing_event_ids: Set of event IDs already in file (to skip)

    Returns:
        List of unique events (deduplicated by event ID)
    """
    all_events = []
    seen_event_ids = existing_event_ids.copy() if existing_event_ids else set()
    initial_count = len(seen_event_ids)
    page = 0
    limit = 50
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

            if total_count is None:
                total_count = count
                print(f"Total events found: {total_count}")
                print(f"Fetching up to {min(max_pages * limit, total_count)} events...")
                print()

            if not events:
                print("No more events to fetch.")
                break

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

            if fetched >= total_count:
                print("All events fetched!")
                break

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


def calculate_event_times(regular_opening_hours, current_time=None):
    """
    Calculate start_local and end_local based on opening hours

    If currently open: start_local = now, end_local = closing time
    If currently closed: start_local = next opening, end_local = next closing

    Args:
        regular_opening_hours: regularOpeningHours object from Google Places
        current_time: datetime object (defaults to now in Atlanta timezone)

    Returns:
        Tuple of (start_local, end_local) as ISO strings, or (None, None) if unable to parse
    """
    if not regular_opening_hours:
        return None, None

    # Get current time (assume Atlanta is EST/EDT, UTC-5/-4)
    # For simplicity, we'll use local system time
    if current_time is None:
        current_time = datetime.now()

    # Get periods (list of open/close times)
    periods = regular_opening_hours.get("periods", [])
    if not periods:
        return None, None

    # Get current day of week (0=Monday in Python, but Google uses 0=Sunday)
    # Convert: Python's weekday() returns 0=Mon, 6=Sun
    # Google uses: 0=Sun, 1=Mon, ..., 6=Sat
    python_weekday = current_time.weekday()
    google_day = (python_weekday + 1) % 7  # Convert to Google's format

    current_minutes = current_time.hour * 60 + current_time.minute

    # Build a list of all periods sorted by day and time
    # Each period spans from open to close (might cross midnight)
    all_periods = []
    for period in periods:
        open_info = period.get("open", {})
        close_info = period.get("close")

        if not open_info:
            continue

        open_day = open_info.get("day")
        open_hour = open_info.get("hour", 0)
        open_minute = open_info.get("minute", 0)

        # Handle 24-hour places (no close time)
        if not close_info:
            # Place is open 24 hours - use end of day as close time
            close_day = open_day
            close_hour = 23
            close_minute = 59
        else:
            close_day = close_info.get("day")
            close_hour = close_info.get("hour", 0)
            close_minute = close_info.get("minute", 0)

        all_periods.append({
            "open_day": open_day,
            "open_minutes": open_hour * 60 + open_minute,
            "close_day": close_day,
            "close_minutes": close_hour * 60 + close_minute,
        })

    if not all_periods:
        return None, None

    # Check if currently open
    is_currently_open = False
    current_period = None

    for period in all_periods:
        open_day = period["open_day"]
        close_day = period["close_day"]
        open_minutes = period["open_minutes"]
        close_minutes = period["close_minutes"]

        # Check if current time falls within this period
        # Handle same-day periods
        if open_day == close_day == google_day:
            if open_minutes <= current_minutes <= close_minutes:
                is_currently_open = True
                current_period = period
                break
        # Handle periods that span to next day
        elif open_day == google_day and close_day == (google_day + 1) % 7:
            if current_minutes >= open_minutes:
                is_currently_open = True
                current_period = period
                break
        # Handle if we're in the "close" part of a period from yesterday
        elif close_day == google_day and open_day == (google_day - 1) % 7:
            if current_minutes <= close_minutes:
                is_currently_open = True
                current_period = period
                break

    if is_currently_open and current_period:
        # Currently open: start = now, end = closing time
        start_local = current_time.isoformat()

        # Calculate closing time
        close_day_offset = 0
        if current_period["close_day"] != google_day:
            # Closes tomorrow
            close_day_offset = 1

        close_time = current_time.replace(
            hour=current_period["close_minutes"] // 60,
            minute=current_period["close_minutes"] % 60,
            second=0,
            microsecond=0
        ) + timedelta(days=close_day_offset)

        end_local = close_time.isoformat()
    else:
        # Currently closed: find next opening
        next_period = None
        min_minutes_until_open = float('inf')

        for period in all_periods:
            open_day = period["open_day"]
            open_minutes = period["open_minutes"]

            # Calculate days until this opening
            days_until = (open_day - google_day) % 7

            # If same day but already passed, it's next week
            if days_until == 0 and open_minutes <= current_minutes:
                days_until = 7

            minutes_until = days_until * 24 * 60 + open_minutes - current_minutes

            if minutes_until > 0 and minutes_until < min_minutes_until_open:
                min_minutes_until_open = minutes_until
                next_period = period

        if not next_period:
            # Fallback: use first period
            next_period = all_periods[0]
            days_until = (next_period["open_day"] - google_day) % 7
            if days_until == 0:
                days_until = 7
        else:
            days_until = int(min_minutes_until_open // (24 * 60))

        # Calculate opening time
        open_time = current_time.replace(
            hour=next_period["open_minutes"] // 60,
            minute=next_period["open_minutes"] % 60,
            second=0,
            microsecond=0
        ) + timedelta(days=days_until)

        # Calculate closing time
        close_day_offset = 0
        if next_period["close_day"] != next_period["open_day"]:
            close_day_offset = 1

        close_time = open_time.replace(
            hour=next_period["close_minutes"] // 60,
            minute=next_period["close_minutes"] % 60,
            second=0,
            microsecond=0
        ) + timedelta(days=close_day_offset)

        start_local = open_time.isoformat()
        end_local = close_time.isoformat()

    return start_local, end_local


def _build_atlanta_grid(rows=7, cols=7):
    """
    Build a grid of (lat, lng) center-points covering metro Atlanta.

    Bounding box (approx):
        NW corner: 33.88, -84.55
        SE corner: 33.65, -84.25

    Returns list of (lat, lng) tuples and recommended per-point radius in meters.
    """
    lat_min, lat_max = 33.65, 33.88
    lng_min, lng_max = -84.55, -84.25

    lat_step = (lat_max - lat_min) / (rows - 1)
    lng_step = (lng_max - lng_min) / (cols - 1)

    points = []
    for r in range(rows):
        for c in range(cols):
            lat = lat_min + r * lat_step
            lng = lng_min + c * lng_step
            points.append((round(lat, 5), round(lng, 5)))

    # Each cell is ~2.6 km lat × 3.3 km lng; radius 2.5 km gives good overlap
    return points, 2500.0


def _extract_weekly_hours(regular_opening_hours):
    """
    Extract a clean weekly-schedule dict from the Google Places
    regularOpeningHours object.

    Returns a dict like:
    {
        "periods": [
            {"open": {"day": 0, "hour": 9, "minute": 0},
             "close": {"day": 0, "hour": 17, "minute": 0}},
            ...
        ],
        "weekday_text": ["Monday: 9:00 AM – 5:00 PM", ...]
    }
    or None if the data is missing / unparseable.
    """
    if not regular_opening_hours:
        return None

    periods = regular_opening_hours.get("periods")
    weekday_text = regular_opening_hours.get("weekdayDescriptions", [])

    if not periods:
        return None

    clean_periods = []
    for p in periods:
        open_info = p.get("open")
        if not open_info:
            continue
        entry = {
            "open": {
                "day": open_info.get("day", 0),
                "hour": open_info.get("hour", 0),
                "minute": open_info.get("minute", 0),
            }
        }
        close_info = p.get("close")
        if close_info:
            entry["close"] = {
                "day": close_info.get("day", 0),
                "hour": close_info.get("hour", 0),
                "minute": close_info.get("minute", 0),
            }
        else:
            # 24-hour period — no close
            entry["close"] = None
        clean_periods.append(entry)

    return {
        "periods": clean_periods,
        "weekday_text": weekday_text,
    }


def fetch_all_google_places(client, latitude=None, longitude=None, radius=10000.0, existing_place_titles=None):
    """
    Fetch places from Google Places across a 7×7 grid covering metro Atlanta.

    Uses 3 broad type-group batches per grid point (~147 API calls total).
    Stores:
      - title, description (optional), start_local, end_local
      - location [lat, lng], categories (Google types)
      - opening_hours: full weekly schedule JSON (or null)

    Places WITHOUT regularOpeningHours are kept (opening_hours=null,
    start/end still set to 2099 sentinel so they appear as "always open").

    Args:
        client: GooglePlacesClient instance
        latitude / longitude: ignored (grid covers all of Atlanta)
        radius: ignored (grid uses its own radius)
        existing_place_titles: Set of titles already fetched (skip dupes)

    Returns:
        List of place dicts ready for ingestion.
    """
    all_places = []
    seen_titles = existing_place_titles.copy() if existing_place_titles else set()
    initial_count = len(seen_titles)
    duplicates_skipped = 0
    filtered_out = 0

    # --- Grid ---
    grid_points, grid_radius = _build_atlanta_grid(rows=10, cols=10)

    # --- Type batches (6 groups for broader coverage) ---
    type_batches = [
        # Batch 1 — Entertainment & attractions
        [
            "tourist_attraction", "museum", "art_gallery", "amusement_park",
            "aquarium", "zoo", "movie_theater", "night_club", "casino",
            "bowling_alley", "performing_arts_theater", "stadium", "spa",
        ],
        # Batch 2 — Food & drink
        [
            "restaurant", "cafe", "bar", "bakery", "meal_takeaway",
            "meal_delivery", "ice_cream_shop", "coffee_shop",
        ],
        # Batch 3 — Shopping & retail
        [
            "shopping_mall", "department_store", "clothing_store", "book_store",
            "electronics_store", "jewelry_store", "shoe_store", "gift_shop",
            "pet_store", "sporting_goods_store", "store",
        ],
        # Batch 4 — Fitness, wellness & outdoors
        [
            "gym", "park", "hiking_area", "golf_course", "swimming_pool",
            "ski_resort", "skateboard_park", "dog_park", "playground",
            "campground", "marina", "national_park",
        ],
        # Batch 5 — Culture, education & services
        [
            "library", "church", "hindu_temple", "mosque", "synagogue",
            "university", "community_center", "convention_center",
            "visitor_center", "city_hall",
        ],
        # Batch 6 — Lodging & nightlife
        [
            "lodging", "hotel", "bed_and_breakfast", "resort_hotel",
            "event_venue", "banquet_hall", "beauty_salon", "hair_salon",
            "barbershop", "nail_salon",
        ],
    ]

    total_queries = len(grid_points) * len(type_batches)
    query_num = 0

    print(f"Fetching places from Google Places (grid search)...")
    print(f"Grid: {len(grid_points)} points × {len(type_batches)} type batches = {total_queries} queries")
    print(f"Per-point radius: {grid_radius/1000:.1f} km")
    print(f"Stores: opening_hours as full weekly schedule JSON")
    print("-" * 80)

    for pt_idx, (pt_lat, pt_lng) in enumerate(grid_points):
        for batch_idx, type_group in enumerate(type_batches):
            query_num += 1

            try:
                if query_num % 10 == 1 or query_num == total_queries:
                    print(
                        f"Query {query_num}/{total_queries}  "
                        f"grid[{pt_idx}] ({pt_lat},{pt_lng})  "
                        f"batch {batch_idx+1}/{len(type_batches)}  "
                        f"unique so far: {len(all_places)}"
                    )

                results = client.search_nearby(
                    latitude=pt_lat,
                    longitude=pt_lng,
                    radius=grid_radius,
                    included_types=type_group,
                    max_results=20,
                    rank_preference="POPULARITY",
                )

                places = results.get("places", [])
                if not places:
                    continue

                for place in places:
                    display_name = place.get("displayName")
                    location = place.get("location")
                    types = place.get("types")

                    # Minimum required: name + location + types
                    if not display_name or not location or not types:
                        filtered_out += 1
                        continue

                    title = display_name.get("text") if isinstance(display_name, dict) else None
                    if not title:
                        filtered_out += 1
                        continue

                    # Deduplicate
                    if title in seen_titles:
                        duplicates_skipped += 1
                        continue

                    # Description (optional)
                    editorial_summary = place.get("editorialSummary")
                    description = ""
                    if isinstance(editorial_summary, dict):
                        description = editorial_summary.get("text", "")

                    # Coordinates
                    lat = location.get("latitude") if isinstance(location, dict) else None
                    lng = location.get("longitude") if isinstance(location, dict) else None
                    if lat is None or lng is None:
                        filtered_out += 1
                        continue

                    # Opening hours — store full weekly schedule
                    raw_hours = place.get("regularOpeningHours")
                    opening_hours = _extract_weekly_hours(raw_hours)

                    # start/end: derive from hours or use sentinel
                    if raw_hours:
                        start_local, end_local = calculate_event_times(raw_hours)
                        if not start_local or not end_local:
                            # Fallback sentinel — treat as always open
                            start_local = "2099-12-31T00:00:00"
                            end_local = "2099-12-31T23:59:59"
                    else:
                        # No hours data — treat as always open
                        start_local = "2099-12-31T00:00:00"
                        end_local = "2099-12-31T23:59:59"

                    filtered_place = {
                        "title": title,
                        "description": description,
                        "start_local": start_local,
                        "end_local": end_local,
                        "location": [lat, lng],
                        "categories": types,
                        "opening_hours": opening_hours,
                    }

                    seen_titles.add(title)
                    all_places.append(filtered_place)

                # Rate-limit: 0.3 s between requests
                if query_num < total_queries:
                    time.sleep(0.3)

            except Exception as e:
                print(f"  → Error on query {query_num}: {e}")
                continue

    print("-" * 80)
    print(f"New places fetched: {len(all_places)}")
    print(f"Places filtered out (missing name/location): {filtered_out}")
    if duplicates_skipped > 0:
        print(f"Duplicates skipped (including {initial_count} from existing file): {duplicates_skipped}")
    elif initial_count > 0:
        print(f"Places skipped (already in file): {initial_count}")

    return all_places


def save_to_json(items, filename, source_name):
    """
    Save items to JSON file with deduplication verification

    Args:
        items: List of event/place dictionaries
        filename: Output filename
        source_name: Data source name (PredictHQ or Google Places)
    """
    # Extra safety: deduplicate one more time
    # Use ID for events, title for places
    seen_keys = set()
    unique_items = []
    final_duplicates = 0

    for item in items:
        # For PredictHQ events, use ID; for Google Places, use title
        item_key_value = item.get("id") or item.get("title")
        if item_key_value and item_key_value not in seen_keys:
            seen_keys.add(item_key_value)
            unique_items.append(item)
        elif item_key_value:
            final_duplicates += 1

    if final_duplicates > 0:
        print(f"Warning: Removed {final_duplicates} duplicate(s) during final save check")

    item_key = "events" 

    output = {
        "metadata": {
            f"total_{item_key}": len(unique_items),
            "fetched_at": datetime.now().isoformat(),
            "source": source_name,
            "unique_identifiers": len(seen_keys)
        },
        item_key: unique_items
    }

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Items saved to {filename}")
    print(f"Unique items in file: {len(unique_items)}")
    print(f"File size: {len(json.dumps(output)) / 1024 / 1024:.2f} MB")


def main():
    parser = argparse.ArgumentParser(description="Fetch events or places in Atlanta")
    parser.add_argument(
        "source",
        choices=["predicthq", "google_places"],
        help="Data source: predicthq for events, google_places for places"
    )
    args = parser.parse_args()

    print("=" * 80)
    print(f"Atlanta {'Events' if args.source == 'predicthq' else 'Places'} Fetcher")
    print(f"Source: {args.source}")
    print("=" * 80)
    print()

    today = datetime.now()

    if args.source == "predicthq":
        # PredictHQ workflow
        client = PredictHQClient()

        filename = f"atlanta_events_predicthq_{today.strftime('%Y%m%d')}.json"

        print("Step 0: Checking for existing events file...")
        existing_items, existing_ids = load_existing_events(filename)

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

        print("Step 2: Setting date range...")
        start_date = today.strftime("%Y-%m-%d")
        end_date = (today + timedelta(days=3)).strftime("%Y-%m-%d")
        print(f"Start: {start_date}")
        print(f"End: {end_date}")
        print()

        print("Step 3: Categories filter...")
        categories = None
        print("Categories: ALL (no filter)")
        print()

        print("Step 4: Fetching events...")
        print()

        new_items = fetch_all_predicthq_events(
            client=client,
            place_id=place_id,
            start_date=start_date,
            end_date=end_date,
            category=categories,
            max_pages=100,
            existing_event_ids=existing_ids
        )

        location_name = place_name
        date_info = f"{start_date} to {end_date}"

    else:  # google_places
        # Google Places workflow — 7×7 grid across metro Atlanta
        client = GooglePlacesClient()

        filename = f"atlanta_google_places_{today.strftime('%Y%m%d')}.json"

        print("Step 0: Checking for existing places file...")
        existing_items, existing_ids = load_existing_events(filename)

        print("Step 1: Grid search across metro Atlanta...")
        print("  7×7 grid  ×  3 type batches  ≈ 147 API calls")
        print()

        print("Step 2: Fetching places...")
        print()

        new_items = fetch_all_google_places(
            client=client,
            existing_place_titles=existing_ids,
        )

        location_name = "Atlanta, GA"
        date_info = "N/A (places are persistent)"

    # Merge existing items with new items
    all_items = existing_items + new_items

    if not all_items:
        print("No items found.")
        return

    print()

    # Save to JSON
    print("Step 3: Saving to JSON...")
    source_name = "PredictHQ" if args.source == "predicthq" else "Google Places"
    save_to_json(all_items, filename, source_name)

    print()
    print("=" * 80)
    print("Summary")
    print("=" * 80)
    print(f"Location: {location_name}")
    print(f"Date Range: {date_info}")
    print(f"Existing Items: {len(existing_items)}")
    print(f"New Items: {len(new_items)}")
    print(f"Total Items in File: {len(all_items)}")
    print(f"Output File: {filename}")
    print()

    # Show sample item
    sample_items = new_items if new_items else existing_items
    if sample_items:
        print(f"Sample {'Event' if args.source == 'predicthq' else 'Place'} (newest):")
        print("-" * 80)
        sample = sample_items[0]

        if args.source == "predicthq":
            print(f"Title: {sample.get('title')}")
            print(f"Category: {sample.get('category')}")
            print(f"Start: {sample.get('start')}")
            print(f"PHQ Rank: {sample.get('rank')}")
            if sample.get('description'):
                desc = sample.get('description')
                print(f"Description: {desc[:150]}..." if len(desc) > 150 else f"Description: {desc}")
        else:
            # Google Places format (filtered)
            print(f"Title: {sample.get('title', 'N/A')}")
            print(f"Start: {sample.get('start_local', 'N/A')}")
            print(f"End: {sample.get('end_local', 'N/A')}")
            lat = sample.get('lat', 'N/A')
            lng = sample.get('lng', 'N/A')
            print(f"Location: {lat}, {lng}")
            categories = sample.get('categories', [])
            if categories:
                print(f"Categories: {', '.join(categories[:3])}{'...' if len(categories) > 3 else ''}")
            desc = sample.get('description', '')
            if desc:
                print(f"Description: {desc[:150]}..." if len(desc) > 150 else f"Description: {desc}")

    print()
    print("Done! ✓")


if __name__ == "__main__":
    main()
