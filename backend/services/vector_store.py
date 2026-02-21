from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import math
from typing import Any

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http import models as qmodels
except Exception:  # pragma: no cover - optional dependency path
    QdrantClient = None
    qmodels = None


@dataclass
class VectorEventPoint:
    event_id: int
    vibe_vector: list[float]  # 11-dim vibe embedding
    category_vector: list[float]  # 64-dim category embedding
    payload: dict[str, Any]


@dataclass
class VectorMatch:
    event_id: int
    score: float
    payload: dict[str, Any]


class VectorStore(ABC):
    @abstractmethod
    def upsert_events(self, points: list[VectorEventPoint]) -> None:
        raise NotImplementedError

    @abstractmethod
    def search(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
        vector_name: str = "vibe",  # "vibe" or "category"
    ) -> list[VectorMatch]:
        raise NotImplementedError


class InMemoryVectorStore(VectorStore):
    def __init__(self) -> None:
        self._points: dict[int, VectorEventPoint] = {}

    def upsert_events(self, points: list[VectorEventPoint]) -> None:
        for point in points:
            self._points[point.event_id] = point

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
        vector_name: str = "vibe",
    ) -> list[VectorMatch]:
        ranked: list[VectorMatch] = []
        for point in self._points.values():
            if not _passes_filters(point.payload, filters):
                continue
            # Choose which vector to use based on vector_name
            event_vector = point.vibe_vector if vector_name == "vibe" else point.category_vector
            ranked.append(
                VectorMatch(
                    event_id=point.event_id,
                    score=_cosine_similarity(query_vector, event_vector),
                    payload=point.payload,
                )
            )

        ranked.sort(key=lambda item: (-item.score, item.event_id))
        return ranked[:top_k]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _passes_filters(payload: dict[str, Any], filters: dict[str, Any] | None) -> bool:
    if not filters:
        return True

    start_time_epoch = payload.get("start_time_epoch")
    if filters.get("start_time_epoch_gte") is not None and start_time_epoch is not None:
        if start_time_epoch < filters["start_time_epoch_gte"]:
            return False

    if filters.get("start_time_epoch_lte") is not None and start_time_epoch is not None:
        if start_time_epoch > filters["start_time_epoch_lte"]:
            return False

    excluded_ids = set(filters.get("exclude_event_ids") or [])
    if payload.get("event_id") in excluded_ids:
        return False

    required_tags = set(filters.get("tags_any") or [])
    if required_tags:
        payload_tags = set(payload.get("categories") or [])
        if not payload_tags.intersection(required_tags):
            return False

    return True


class QdrantVectorStore(VectorStore):
    def __init__(
        self,
        url: str,
        api_key: str | None,
        collection_name: str,
        vibe_dim: int = 11,
        category_dim: int = 64,
    ) -> None:
        if QdrantClient is None or qmodels is None:
            raise RuntimeError("qdrant-client is not installed.")

        self.collection_name = collection_name
        self.vibe_dim = vibe_dim
        self.category_dim = category_dim
        self.client = QdrantClient(url=url, api_key=api_key, timeout=10)
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        existing = {collection.name for collection in self.client.get_collections().collections}
        if self.collection_name in existing:
            return

        # Create collection with named vectors
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "vibe": qmodels.VectorParams(size=self.vibe_dim, distance=qmodels.Distance.COSINE),
                "category": qmodels.VectorParams(size=self.category_dim, distance=qmodels.Distance.COSINE),
            },
        )

    def upsert_events(self, points: list[VectorEventPoint]) -> None:
        if not points:
            return

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                qmodels.PointStruct(
                    id=point.event_id,
                    vector={
                        "vibe": point.vibe_vector,
                        "category": point.category_vector,
                    },
                    payload=point.payload
                )
                for point in points
            ],
        )

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
        vector_name: str = "vibe",
    ) -> list[VectorMatch]:
        query_filter = _build_qdrant_filter(filters)

        try:
            hits = self.client.search(
                collection_name=self.collection_name,
                query_vector=(vector_name, query_vector),  # Named vector search
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
            )
            print(f'num hits ({vector_name}):', len(hits))
        except TypeError:
            # Compatibility with newer qdrant-client API.
            hits = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                using=vector_name,  # Named vector for new API
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
            ).points
            print(f'num hits with new api ({vector_name}):', len(hits))

        matches: list[VectorMatch] = []
        for item in hits:
            payload = dict(item.payload or {})
            event_id = payload.get("event_id")
            if event_id is None:
                event_id = int(item.id)
            matches.append(VectorMatch(event_id=int(event_id), score=float(item.score), payload=payload))

        matches.sort(key=lambda m: (-m.score, m.event_id))
        return matches


def _build_qdrant_filter(filters: dict[str, Any] | None):
    if not filters or qmodels is None:
        return None

    must: list[Any] = []
    must_not: list[Any] = []

    if filters.get("start_time_epoch_gte") is not None:
        must.append(
            qmodels.FieldCondition(
                key="start_time_epoch",
                range=qmodels.Range(gte=float(filters["start_time_epoch_gte"])),
            )
        )

    if filters.get("start_time_epoch_lte") is not None:
        must.append(
            qmodels.FieldCondition(
                key="start_time_epoch",
                range=qmodels.Range(lte=float(filters["start_time_epoch_lte"])),
            )
        )

    tags_any = filters.get("tags_any") or []
    if tags_any:
        must.append(qmodels.FieldCondition(key="categories", match=qmodels.MatchAny(any=list(tags_any))))

    exclude_event_ids = filters.get("exclude_event_ids") or []
    if exclude_event_ids:
        must_not.append(qmodels.FieldCondition(key="event_id", match=qmodels.MatchAny(any=list(exclude_event_ids))))

    if not must and not must_not:
        return None

    return qmodels.Filter(must=must, must_not=must_not)


def create_vector_store(config: dict[str, Any]) -> VectorStore:
    provider = (config.get("VECTOR_DB_PROVIDER") or "").lower()
    if provider == "inmemory":
        return InMemoryVectorStore()

    if provider in {"", "qdrant"}:
        return QdrantVectorStore(
            url=config["QDRANT_URL"],
            api_key=config.get("QDRANT_API_KEY"),
            collection_name=config["QDRANT_COLLECTION"],
            vibe_dim=int(config["VIBE_DIM"]),
            category_dim=int(config["CATEGORY_DIM"]),
        )

    if provider == "pinecone":
        raise RuntimeError("Pinecone provider is not implemented in this MVP build.")

    raise ValueError(f"Unsupported VECTOR_DB_PROVIDER: {provider}")
