"""
Activity categorizer — powered by Gemini.
Asks the user what they want to do, then maps it to categories from categories.csv.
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


def load_categories(csv_path: pathlib.Path) -> list[str]:
    """Load flat category names from categories.csv."""
    categories: list[str] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("Category Name"):
                categories.append(row["Category Name"].strip())
    return categories


def build_prompt(user_input: str, categories: list[str]) -> str:
    category_list = "\n".join(f"- {c}" for c in categories)
    return f"""You are an activity classifier. The user wants to do the following activity:

"{user_input}"

Your task is to classify this activity using the category taxonomy below.

Rules:
1. Return valid JSON with exactly one key: "categories" (array of strings).
2. "categories" must contain one or more values copied verbatim from the Categories list.
3. Do NOT invent new values or modify any category name.
4. Return only the JSON object — no explanation or extra text.

Categories:
{category_list}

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

    # Load categories
    csv_path = root / "categories.csv"
    if not csv_path.exists():
        print(f"ERROR: categories.csv not found at {csv_path}")
        return
    categories = load_categories(csv_path)
    print(f"Loaded {len(categories)} categories.\n")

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
    prompt = build_prompt(user_input, categories)
    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"},
    )

    try:
        result = json.loads(response.text.strip())
        result_categories = result.get("categories", [])

        valid_categories = [c for c in result_categories if c in categories]

        if valid_categories:
            print(f"\nCategories: {', '.join(valid_categories)}")
        else:
            print(f"\nUnrecognized categories: {result_categories}")

    except (json.JSONDecodeError, AttributeError):
        print(f"\nGemini returned unexpected output:\n{response.text}")


if __name__ == "__main__":
    main()
