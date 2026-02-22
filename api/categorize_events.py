#!/usr/bin/env python3
"""
Categorize events using Gemini AI.
Reads filtered events JSON, categorizes each event using the flat categories
from categories.csv, and saves the enriched events.
"""

import json
import csv
import os
import sys
import time
from pathlib import Path


def load_env_file(path: str) -> dict[str, str]:
    """Load environment variables from .env file"""
    env: dict[str, str] = {}
    try:
        for line in Path(path).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return env


def load_categories(csv_path: Path) -> list[str]:
    """Load flat category names from categories.csv."""
    categories: list[str] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("Category Name"):
                categories.append(row["Category Name"].strip())
    return categories


def categorize_events_in_batches(
    events: list[dict],
    categories: list[str],
    model,
    batch_size: int = 30,
) -> list[dict]:
    """
    Process events in batches to respect the 15 RPM free tier limit
    while maximizing the 1M token context window.
    Each event is enriched with "categories" (list).
    """
    category_list = "\n".join(f"- {c}" for c in categories)
    categorized_events = []

    print("-" * 80)
    print(f"Categorizing {len(events)} events in batches of {batch_size}...")

    for i in range(0, len(events), batch_size):
        batch = events[i : i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(events) + batch_size - 1) // batch_size
        print(f"Processing batch {batch_num}/{total_batches} ({len(batch)} events)...")

        events_for_prompt = [
            {
                "id": j,
                "title": ev.get("title", "Untitled"),
                "description": ev.get("description", ""),
            }
            for j, ev in enumerate(batch)
        ]

        prompt = f"""You are an expert event classifier. Categorize each event using ONLY the taxonomy below.

Rules:
1. Return a JSON array where each object has exactly two keys:
   - "id": matching the input id (integer)
   - "categories": array of one or more strings from the Categories list
2. Do NOT invent new values. Copy them verbatim.

Categories:
{category_list}

Events to categorize:
{json.dumps(events_for_prompt, indent=2)}
"""
        try:
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"},
            )

            batch_results = json.loads(response.text.strip())
            batch_results.sort(key=lambda x: x.get("id", 0))

            for result, original_event in zip(batch_results, batch):
                categorized_event = original_event.copy()

                raw_categories = result.get("categories", [])

                categorized_event["categories"] = [c for c in raw_categories if c in categories] or ["Arts and Entertainment"]
                categorized_events.append(categorized_event)

        except Exception as e:
            print(f"  ERROR processing batch {batch_num}: {e}")
            for original_event in batch:
                categorized_event = original_event.copy()
                categorized_event["categories"] = ["Arts and Entertainment"]
                categorized_events.append(categorized_event)

    return categorized_events


def categorize_events_file(input_file: str, output_file: str, delay: float = 0.5):
    """
    Read filtered events JSON, categorize each event using flat categories,
    and save the enriched results.

    Args:
        input_file: Path to filtered events JSON
        output_file: Path to output JSON
        delay: Delay between API calls in seconds (to avoid rate limits)
    """
    print(f"Reading filtered events from: {input_file}")

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: File not found: {input_file}")
        return
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in {input_file}: {e}")
        return

    events = data.get("events", [])
    if not events:
        print("ERROR: No events found in file")
        return

    print(f"Found {len(events)} events to categorize\n")

    # Setup Gemini
    script_dir = Path(__file__).parent
    env = load_env_file(script_dir / ".env") or load_env_file(script_dir / ".env.example")
    api_key = os.getenv("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL") or env.get("GEMINI_MODEL", "gemini-2.0-flash-exp")

    if not api_key:
        print("ERROR: GEMINI_API_KEY not found. Set it in .env or as an env var.")
        return

    # Load categories from categories.csv
    csv_path = script_dir / "categories.csv"
    if not csv_path.exists():
        print(f"ERROR: categories.csv not found at {csv_path}")
        return

    categories = load_categories(csv_path)
    print(f"Loaded {len(categories)} categories\n")

    try:
        import google.generativeai as genai
    except ImportError:
        print("ERROR: Package not installed. Run: pip install google-generativeai")
        return

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    print("Categorizing events...")
    print("-" * 80)

    categorized_events = categorize_events_in_batches(
        events, categories, model, batch_size=50
    )

    print("-" * 80)
    print(f"Categorized {len(categorized_events)} events\n")

    output_data = {
        "metadata": {
            "total_events": len(categorized_events),
            "source_file": input_file,
            "fields": ["title", "description", "start_local", "end_local", "location", "geo", "categories"],
            "categorization_model": model_name,
            "taxonomy": "categories.csv",
        },
        "events": categorized_events,
    }

    print(f"Saving categorized events to: {output_file}")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print("Done!\n")

    if categorized_events:
        print("Sample categorized event:")
        print("-" * 80)
        sample = categorized_events[0]
        print(f"Title:      {sample.get('title')}")
        print(f"Categories: {sample.get('categories')}")
        if sample.get("description"):
            desc = sample["description"]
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
    print("Event Categorization with Gemini")
    print("=" * 80)
    print()

    categorize_events_file(str(input_file), str(output_file))

    print("=" * 80)


if __name__ == "__main__":
    main()
