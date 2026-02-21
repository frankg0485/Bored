#!/usr/bin/env python3
"""
Categorize events using Gemini AI
Reads filtered events JSON, categorizes each event, and saves with categories field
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
    """Load categories from CSV file"""
    categories = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for row in reader:
            if row and row[0].strip():
                categories.append(row[0].strip())
    return categories


def build_categorization_prompt(title: str, description: str, categories: list[str]) -> str:
    """Build prompt for Gemini to categorize an event"""
    category_list = "\n".join(f"- {c}" for c in categories)

    # Combine title and description for context
    event_info = f"Title: {title}\nDescription: {description}"

    return f"""You are an event classifier. You need to categorize the following event:

{event_info}

Your task is to pick one or more best matching categories from the list below.

Rules:
1. You MUST return one or more category names, copied verbatim from the list.
2. The categories should be a comma separated list (no spaces after commas).
3. Do NOT invent a new category or modify any category name.
4. Do NOT include any explanation, punctuation, or extra text — only the category names.
5. Choose the most specific categories that apply to this event.
6. You may return multiple categories if the event fits multiple types (e.g., a music festival could be "Music Festival,Concert Hall").

Categories:
{category_list}

Best matching categories:"""


def categorize_events_in_batches(events: list[dict], categories: list[str], model, batch_size: int = 30) -> list[dict]:
    """
    Process events in batches to respect the 15 RPM free tier limit 
    while maximizing the 1M token context window.
    """
    category_list = "\n".join(f"- {c}" for c in categories)
    categorized_events = []
    
    print("-" * 80)
    print(f"Categorizing {len(events)} events in batches of {batch_size}...")
    
    for i in range(0, len(events), batch_size):
        batch = events[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(events) + batch_size - 1) // batch_size
        print(f"Processing batch {batch_num}/{total_batches} ({len(batch)} events)...")
        
        # Prepare a lightweight version of events for the prompt to save tokens
        events_for_prompt = [
            {
                "id": j, # Use a local index to map responses back to the original event
                "title": ev.get("title", "Untitled"), 
                "description": ev.get("description", "")
            }
            for j, ev in enumerate(batch)
        ]
        
        prompt = f"""You are an expert event classifier. You are provided with a JSON list of events. 
Categorize each event using ONLY the following categories. 

Rules:
1. Choose the most specific categories that apply.
2. You MUST return a JSON array where each object has exactly two keys: "id" (matching the input id) and "categories" (an array of strings).
3. Do NOT invent new categories. Copy them exactly as provided.

Categories:
{category_list}

Events to categorize:
{json.dumps(events_for_prompt, indent=2)}
"""
        try:
            # Force Gemini to return structured JSON
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            
            # Parse the JSON response directly
            batch_results = json.loads(response.text.strip())
            
            # Map the results back to the original events in the batch
            # We sort by ID just in case the LLM returns them out of order
            batch_results.sort(key=lambda x: x.get("id", 0))
            
            for result, original_event in zip(batch_results, batch):
                categorized_event = original_event.copy()
                
                # Extract and validate categories
                raw_cats = result.get("categories", [])
                valid_cats = [c for c in raw_cats if c in categories]
                
                categorized_event["categories"] = valid_cats if valid_cats else ["General Entertainment"]
                categorized_events.append(categorized_event)
                
        except Exception as e:
            print(f"  ERROR processing batch {batch_num}: {e}")
            # Fallback for the whole batch on failure so the script doesn't completely die
            for original_event in batch:
                categorized_event = original_event.copy()
                categorized_event["categories"] = ["General Entertainment"]
                categorized_events.append(categorized_event)
                
    return categorized_events


def categorize_events_file(input_file: str, output_file: str, delay: float = 0.5):
    """
    Read filtered events JSON, categorize each event, and save with categories

    Args:
        input_file: Path to filtered events JSON
        output_file: Path to output JSON
        delay: Delay between API calls in seconds (to avoid rate limits)
    """
    print(f"Reading filtered events from: {input_file}")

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

    print(f"Found {len(events)} events to categorize")
    print()

    # Setup Gemini
    script_dir = Path(__file__).parent
    env = load_env_file(script_dir / ".env") or load_env_file(script_dir / ".env.example")
    api_key = os.getenv("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL") or env.get("GEMINI_MODEL", "gemini-2.0-flash-exp")

    if not api_key:
        print("ERROR: GEMINI_API_KEY not found. Set it in .env or as an env var.")
        return

    # Load categories
    csv_path = script_dir / "categories.csv"
    if not csv_path.exists():
        print(f"ERROR: categories.csv not found at {csv_path}")
        return

    categories = load_categories(csv_path)
    print(f"Loaded {len(categories)} categories")
    print()

    # Import Gemini
    try:
        import google.generativeai as genai
    except ImportError:
        print("ERROR: Package not installed. Run: pip install google-generativeai")
        return

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    # Categorize each event
    print("Categorizing events...")
    print("-" * 80)

    categorized_events = categorize_events_in_batches(events, categories, model, batch_size=50)

    print("-" * 80)
    print(f"Categorized {len(categorized_events)} events")
    print()

    # Save to output file
    output_data = {
        "metadata": {
            "total_events": len(categorized_events),
            "source_file": input_file,
            "fields": ["title", "description", "start_local", "end_local", "location", "geo", "categories"],
            "categorization_model": model_name
        },
        "events": categorized_events
    }

    print(f"Saving categorized events to: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"Done!")
    print()

    # Show sample
    if categorized_events:
        print("Sample categorized event:")
        print("-" * 80)
        sample = categorized_events[0]
        print(f"Title: {sample.get('title')}")
        print(f"Categories: {sample.get('categories')}")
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
    print("Event Categorization with Gemini")
    print("=" * 80)
    print()

    categorize_events_file(str(input_file), str(output_file))

    print("=" * 80)


if __name__ == "__main__":
    main()
