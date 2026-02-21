from __future__ import annotations

import os
from typing import Any


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


class Config:
    DEBUG = False
    TESTING = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class TestingConfig(Config):
    TESTING = True


class DevelopmentConfig(Config):
    DEBUG = True


def from_env() -> dict[str, Any]:
    return {
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL", "sqlite:///bored.db"),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "VECTOR_DB_PROVIDER": os.getenv("VECTOR_DB_PROVIDER", "qdrant"),
        "QDRANT_URL": os.getenv("QDRANT_URL", "http://qdrant:6333"),
        "QDRANT_API_KEY": os.getenv("QDRANT_API_KEY"),
        "QDRANT_COLLECTION": os.getenv("QDRANT_COLLECTION", "events"),
        "VIBE_DIM": _int_env("VIBE_DIM", 11),  # Vibe vector dimension (fuzzy search)
        "CATEGORY_DIM": _int_env("CATEGORY_DIM", 64),  # Category embedding dimension (specific search)
        "EMBEDDING_BATCH_SIZE": _int_env("EMBEDDING_BATCH_SIZE", 100),
        "ENABLE_GEMINI": _bool_env("ENABLE_GEMINI", True),
        "GEMINI_MODEL": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        "GEMINI_CATEGORY_EMBEDDING_MODEL": os.getenv("GEMINI_CATEGORY_EMBEDDING_MODEL", "gemini-embedding-001"),
        "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY"),
        "DEFAULT_CANDIDATE_K": _int_env("DEFAULT_CANDIDATE_K", 100),
        "DEFAULT_PLAN_K": _int_env("DEFAULT_PLAN_K", 10),
        "SOON_BOOST_HOURS": _float_env("SOON_BOOST_HOURS", 72.0),
        "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO"),
    }
