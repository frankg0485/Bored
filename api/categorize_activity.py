"""
Activity categorizer — powered by Gemini.
Asks the user what they want to do, then maps it to a vibe and parent category
from categories_v3.csv.
"""

import csv
import json
import os
import pathlib


def load_env_file(path: str) -> dict[str, str]:
    env: dict[str, str] = {}
    try:
        for line in pathlib.Path(path).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    except FileNotFoundError:
        pass
    return env


def load_categories_v3(csv_path: pathlib.Path) -> dict:
    """Load unique vibes and parent categories from categories_v3.csv."""
    vibes: set[str] = set()
    parent_categories: set[str] = set()
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("Vibe"):
                vibes.add(row["Vibe"].strip())
            if row.get("Parent_Category"):
                parent_categories.add(row["Parent_Category"].strip())
    return {
        "vibes": sorted(vibes),
        "parent_categories": sorted(parent_categories),
    }


def build_prompt(user_input: str, vibes: list[str], parent_categories: list[str]) -> str:
    vibe_list = "\n".join(f"- {v}" for v in vibes)
    parent_list = "\n".join(f"- {p}" for p in parent_categories)
    return f"""You are an activity classifier. The user wants to do the following activity:

"{user_input}"

Your task is to classify this activity using the taxonomy below.

Rules:
1. Return valid JSON with exactly two keys: "vibes" (array of strings) and "parent_category" (string).
2. "vibes" must contain one or more values copied verbatim from the Vibes list.
3. "parent_category" must be exactly one value copied verbatim from the Parent Categories list.
4. Do NOT invent new values or modify any name.
5. Return only the JSON object — no explanation or extra text.

Vibes:
{vibe_list}

Parent Categories:
{parent_list}

JSON:"""


def main() -> None:
    root = pathlib.Path(__file__).parent

    # Load env
    env = load_env_file(root / ".env") or load_env_file(root / ".env.example")
    api_key = os.getenv("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL") or env.get("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        print("ERROR: GEMINI_API_KEY not found. Set it in .env or as an env var.")
        return

    # Load taxonomy
    csv_path = root / "categories_v3.csv"
    if not csv_path.exists():
        print(f"ERROR: categories_v3.csv not found at {csv_path}")
        return
    taxonomy = load_categories_v3(csv_path)
    vibes = taxonomy["vibes"]
    parent_categories = taxonomy["parent_categories"]
    print(f"Loaded {len(vibes)} vibes and {len(parent_categories)} parent categories.\n")

    # Get user input
    user_input = input("What do you want to do? ").strip()
    if not user_input:
        print("No input provided.")
        return

    # Call Gemini
    try:
        import google.generativeai as genai
    except ImportError:
        print("Package not installed. Run:  pip install google-generativeai")
        return

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    print("\nAsking Gemini...")
    prompt = build_prompt(user_input, vibes, parent_categories)
    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"},
    )

    try:
        result = json.loads(response.text.strip())
        result_vibes = result.get("vibes", [])
        result_parent = result.get("parent_category", "")

        valid_vibes = [v for v in result_vibes if v in vibes]
        valid_parent = result_parent if result_parent in parent_categories else None

        if valid_vibes:
            print(f"\nVibe(s):          {', '.join(valid_vibes)}")
        else:
            print(f"\nUnrecognized vibe(s): {result_vibes}")

        if valid_parent:
            print(f"Parent Category:  {valid_parent}")
        else:
            print(f"Unrecognized parent category: '{result_parent}'")

    except (json.JSONDecodeError, AttributeError):
        print(f"\nGemini returned unexpected output:\n{response.text}")


if __name__ == "__main__":
    main()
