"""In-memory cache of chunk vectors loaded from Qdrant for dual-method search."""

from __future__ import annotations

import numpy as np
from qdrant_client import QdrantClient

from app.models.schemas import KnowledgeDocument
from app.retrieval.indexer import QdrantIndex


class VectorStore:
    def __init__(self, client: QdrantClient, collection_name: str) -> None:
        self.client = client
        self.collection_name = collection_name
        self._documents: list[KnowledgeDocument] = []
        self._matrix: np.ndarray | None = None
        self._loaded = False

    @property
    def size(self) -> int:
        return len(self._documents)

    def ensure_loaded(self) -> bool:
        if self._loaded:
            return self.size > 0
        self._load_from_qdrant()
        return self.size > 0

    def documents(self) -> list[KnowledgeDocument]:
        self.ensure_loaded()
        return self._documents

    def matrix(self) -> np.ndarray:
        self.ensure_loaded()
        if self._matrix is None:
            return np.empty((0, 0))
        return self._matrix

    def _load_from_qdrant(self) -> None:
        self._documents = []
        vectors: list[list[float]] = []
        offset = None

        while True:
            records, next_offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=256,
                offset=offset,
                with_vectors=True,
                with_payload=True,
            )
            if not records:
                break
            for point in records:
                payload = point.payload or {}
                vector = point.vector
                if isinstance(vector, dict):
                    vector = next(iter(vector.values()), None)
                if not vector:
                    continue
                vectors.append([float(v) for v in vector])
                self._documents.append(QdrantIndex._from_payload(payload))
            if next_offset is None:
                break
            offset = next_offset

        if vectors:
            self._matrix = np.array(vectors, dtype=np.float32)
        else:
            self._matrix = np.empty((0, 0), dtype=np.float32)
        self._loaded = True

    def invalidate(self) -> None:
        self._documents = []
        self._matrix = None
        self._loaded = False
