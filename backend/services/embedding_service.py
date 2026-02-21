from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import re
from typing import Iterable

import google.generativeai as genai

from backend.db.models import Event


@dataclass
class InterestProfile:
    cleaned_text: str
    categories: list[str]  # Changed from tags to categories


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip().lower()


def gemini_embedding(
    text: str | list[str],
    api_key: str,
    model: str = "text-embedding-004",
    dim: int = 768
) -> list[float] | list[list[float]]:
    """
    Generate embedding(s) using Gemini API

    Supports both single and batch embedding requests.

    Args:
        text: Single text string or list of texts to embed
        api_key: Gemini API key
        model: Embedding model name
        dim: Embedding dimension (768, 1536, or 3072)

    Returns:
        Single embedding vector if text is a string,
        or list of embedding vectors if text is a list
    """
    genai.configure(api_key=api_key)

    result = genai.embed_content(
        model=f"models/{model}",
        content=text,
        task_type="retrieval_document",  # For indexing documents
        output_dimensionality=dim
    )

    # If input was a list, result['embedding'] contains multiple embeddings
    # If input was a string, result['embedding'] contains a single embedding
    return result['embedding']


def categorize_text_with_gemini(text: str, categories: list[str], api_key: str, model: str = "gemini-2.0-flash-exp") -> list[str]:
    """
    Categorize user text using Gemini API
    Similar to api/categorize_activity.py logic

    Args:
        text: User's interest text
        categories: List of valid categories
        api_key: Gemini API key
        model: Gemini model name for text generation

    Returns:
        List of matching category names
    """
    genai.configure(api_key=api_key)

    category_list = "\n".join(f"- {c}" for c in categories)

    prompt = f"""You are an activity classifier. The user is interested in:

"{text}"

Your task is to pick one or more best matching categories from the list below.

Rules:
1. You MUST return one or more category names, copied verbatim from the list.
2. The categories should be a comma separated list (no spaces after commas).
3. Do NOT invent a new category or modify any category name.
4. Do NOT include any explanation, punctuation, or extra text — only the category names.
5. Choose the most specific categories that apply to this interest.

Categories:
{category_list}

Best matching categories:"""

    gemini_model = genai.GenerativeModel(model)
    response = gemini_model.generate_content(prompt)
    result = response.text.strip()

    # Parse comma-separated categories
    result_categories = [cat.strip() for cat in result.split(',')]

    # Validate and normalize categories
    validated_categories = []
    lower_map = {c.lower(): c for c in categories}

    for category in result_categories:
        # Exact match
        if category in categories:
            validated_categories.append(category)
        else:
            # Case-insensitive fallback
            canonical = lower_map.get(category.lower())
            if canonical:
                validated_categories.append(canonical)

    return validated_categories if validated_categories else ["General Entertainment"]


def classify_text_to_vibes(text: str, api_key: str, model: str = "gemini-2.0-flash-exp") -> list[str]:
    """
    Classify activity text into canonical vibes using Gemini.
    Mirrors api/categorize_activity.py but operates on the 11-dim vibe taxonomy.
    """
    from backend.services.vector_service import VIBES

    genai.configure(api_key=api_key)
    vibe_list = "\n".join(f"- {v}" for v in VIBES)

    prompt = f"""You are an activity classifier. The user wants to do the following activity:

"{text}"

Your task is to classify this activity using the vibe taxonomy below.

Rules:
1. Return valid JSON with exactly one key: "vibes" (array of strings).
2. "vibes" must contain one or more values copied verbatim from the Vibes list.
3. Do NOT invent new values or modify any name.
4. Return only the JSON object — no explanation or extra text.

Vibes:
{vibe_list}

JSON:"""

    gemini_model = genai.GenerativeModel(model)
    response = gemini_model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"},
    )

    result = json.loads(response.text.strip())
    result_vibes = result.get("vibes", [])
    valid_vibes = [v for v in result_vibes if v in VIBES]
    return valid_vibes or ["Social"]


def extract_interest_profile(
    text: str | None,
    explicit_categories: Iterable[str] | None,
    available_categories: list[str],
    api_key: str | None = None,
    model: str = "gemini-2.0-flash-exp",
) -> InterestProfile:
    """
    Extract user interest profile by categorizing text with Gemini

    Args:
        text: User's interest text
        explicit_categories: User-provided categories (optional)
        available_categories: List of all valid categories
        api_key: Gemini API key
        model: Gemini model for categorization

    Returns:
        InterestProfile with cleaned text and categories
    """
    cleaned_text = clean_text(text)
    category_set = {c.strip() for c in explicit_categories or [] if c and c.strip()}

    # Use Gemini to categorize if API key is available and text exists
    if api_key and cleaned_text:
        try:
            gemini_categories = categorize_text_with_gemini(
                cleaned_text,
                available_categories,
                api_key,
                model
            )
            category_set.update(gemini_categories)
        except Exception as e:
            print(f"Warning: Gemini categorization failed: {e}")
            # Fallback to General Entertainment if categorization fails
            if not category_set:
                category_set.add("General Entertainment")

    categories = sorted(category_set)

    return InterestProfile(cleaned_text=cleaned_text, categories=categories)


def deterministic_embedding(text: str, dim: int) -> list[float]:
    """
    Fallback deterministic embedding using hash-based approach
    Used when Gemini API is unavailable
    """
    payload = clean_text(text)
    if not payload:
        payload = "empty"

    values: list[float] = []
    counter = 0
    while len(values) < dim:
        digest = hashlib.sha256(f"{payload}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(digest), 4):
            chunk = digest[i : i + 4]
            if len(chunk) < 4:
                continue
            raw = int.from_bytes(chunk, byteorder="big", signed=False)
            values.append((raw / 0xFFFFFFFF) * 2.0 - 1.0)
            if len(values) == dim:
                break
        counter += 1

    norm = math.sqrt(sum(v * v for v in values))
    if norm == 0.0:
        return [0.0] * dim
    return [v / norm for v in values]


def build_event_embedding(
    categories: list[str],
    api_key: str | None,
    embedding_model: str = "text-embedding-004",
    dim: int = 768
) -> list[float]:
    """
    Build embedding for event categories using Gemini API

    Args:
        categories: List of event categories
        api_key: Gemini API key
        embedding_model: Gemini embedding model name
        dim: Embedding dimension

    Returns:
        Embedding vector
    """
    text = " ".join(categories) if categories else "general event"

    if api_key:
        try:
            return gemini_embedding(text, api_key, embedding_model, dim)
        except Exception as e:
            print(f"Warning: Gemini embedding failed, using fallback: {e}")
            return deterministic_embedding(text, dim)
    else:
        return deterministic_embedding(text, dim)


def build_event_text(event: Event) -> str:
    """
    Build text representation from event categories.
    ONLY uses categories field as per requirements.
    """
    categories = event.categories or []
    return " ".join(categories)
