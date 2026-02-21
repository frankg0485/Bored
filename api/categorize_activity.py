"""
Activity categorizer — powered by Gemini.
Asks the user what they want to do, then maps it to a category from categories.csv.
"""

import csv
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
    categories = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for row in reader:
            if row and row[0].strip():
                categories.append(row[0].strip())
    return categories


def build_prompt(user_input: str, categories: list[str]) -> str:
    category_list = "\n".join(f"- {c}" for c in categories)
    return f"""You are an activity classifier. The user wants to do the following activity:

"{user_input}"

Your task is to pick the single best matching category from the list below.

Rules:
1. You MUST return exactly one or more category names, copied verbatim from the list.
2. The categories should be a comma separated list (no spaces).
3. Do NOT invent a new category or modify any category name.
4. Do NOT include any explanation, punctuation, or extra text — only the category name.

Categories:
{category_list}

Best matching category:"""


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
    response = model.generate_content(prompt)
    result = response.text.strip()

    result_categories = result.split(',')
    # Validate the response is actually from the list
    for category in result_categories:
        if category in categories:
            print(f"\nCategory: {category}")
        else:
            # Try a case-insensitive match as a fallback
            lower_map = {c.lower(): c for c in categories}
            canonical = lower_map.get(category.lower())
            if canonical:
                print(f"\nCategory: {canonical}")
            else:
                print(f"\nGemini returned an unrecognized category: '{category}'")
                print("(The model did not follow instructions — try rephrasing your activity.)")


if __name__ == "__main__":
    main()
