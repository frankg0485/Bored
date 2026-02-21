"""
Quick smoke test for the Gemini API key.
Reads GEMINI_API_KEY and GEMINI_MODEL from .env (or .env.example as fallback).
"""

import os
import pathlib


def load_env_file(path: str) -> dict[str, str]:
    """Parse a .env / .env.example file into a dict (no external deps needed)."""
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


def main() -> None:
    # Load .env first, fall back to .env.example
    root = pathlib.Path(__file__).parent
    env = load_env_file(root / ".env") or load_env_file(root / ".env.example")

    # Allow real env vars to override file values
    api_key = os.getenv("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL") or env.get("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        print("ERROR: GEMINI_API_KEY not found. Set it in .env or as an env var.")
        return

    print(f"Model : {model_name}")
    print(f"Key   : {api_key[:8]}{'*' * (len(api_key) - 8)}")
    print()

    try:
        import google.generativeai as genai  # google-generativeai package
    except ImportError:
        print("Package not installed. Run:  pip install google-generativeai")
        return

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    print("Sending test prompt to Gemini...")
    response = model.generate_content("Say 'Gemini is working!' and nothing else.")
    print("Response:", response.text.strip())
    print("\nGemini API key is valid and working.")


if __name__ == "__main__":
    main()
