#!/usr/bin/env python3
"""
Categorize places using Gemini REST API directly (no grpc dependency).
Reads uncategorized JSON, categorizes via Gemini, writes categorized JSON.
Designed to run reliably in background processes.
"""

import csv
import json
import os
import sys
import time
from pathlib import Path

import requests

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.5-flash"
BATCH_SIZE = 50


def load_categories(csv_path: Path) -> list[str]:
    categories = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("Category Name") or "").strip()
            if name:
                categories.append(name)
    return categories


def call_gemini(prompt: str, api_key: str, model: str = DEFAULT_MODEL) -> str:
    url = GEMINI_API_URL.format(model=model)
    resp = requests.post(
        url,
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        },
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def categorize_batch(batch: list[dict], categories: list[str], api_key: str, model: str) -> list[dict]:
    category_list = "\n".join(f"- {c}" for c in categories)
    events_for_prompt = [
        {"id": j, "title": ev.get("title", ""), "description": ev.get("description", "")}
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
        raw = call_gemini(prompt, api_key, model)
        results = json.loads(raw.strip())
        results.sort(key=lambda x: x.get("id", 0))

        cat_set = set(categories)
        out = []
        for result, original in zip(results, batch):
            ev = original.copy()
            raw_cats = result.get("categories", [])
            ev["categories"] = [c for c in raw_cats if c in cat_set] or ["Arts and Entertainment"]
            out.append(ev)
        return out
    except Exception as e:
        print(f"  ERROR: {e}", flush=True)
        out = []
        for original in batch:
            ev = original.copy()
            ev["categories"] = ["Arts and Entertainment"]
            out.append(ev)
        return out


def main():
    if len(sys.argv) < 3:
        print("Usage: categorize_rest.py <input.json> <output.json>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY env var not set")
        sys.exit(1)

    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)

    # Load data
    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    events = data.get("events", [])
    print(f"Loaded {len(events)} events from {input_file}", flush=True)

    # Load categories
    csv_path = Path(__file__).parent / "categories.csv"
    categories = load_categories(csv_path)
    print(f"Loaded {len(categories)} categories", flush=True)

    # Process in batches
    total_batches = (len(events) + BATCH_SIZE - 1) // BATCH_SIZE
    all_categorized = []

    for i in range(0, len(events), BATCH_SIZE):
        batch = events[i : i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1
        print(f"Batch {batch_num}/{total_batches} ({len(batch)} events)...", flush=True)
        result = categorize_batch(batch, categories, api_key, model)
        all_categorized.extend(result)
        if batch_num < total_batches:
            time.sleep(0.3)

    # Save
    output_data = {
        "metadata": {
            "total_events": len(all_categorized),
            "source_file": input_file,
            "categorization_model": model,
        },
        "events": all_categorized,
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"Done! Saved {len(all_categorized)} categorized events to {output_file}", flush=True)


if __name__ == "__main__":
    main()
