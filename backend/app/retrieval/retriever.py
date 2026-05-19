from dataclasses import dataclass

import numpy as np

from app.models.schemas import KnowledgeDocument, SimilarityMethod
from app.retrieval.indexer import QdrantIndex
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.similarity import (
    cosine_similarity,
    euclidean_distance,
    rank_documents,
)
from app.retrieval.vector_store import VectorStore


@dataclass
class RetrievalResult:
    chunks: list[KnowledgeDocument]
    score: float
    method: SimilarityMethod = SimilarityMethod.cosine


@dataclass
class ScoredChunk:
    document: KnowledgeDocument
    score: float
    raw_score: float
    method: SimilarityMethod


@dataclass
class MethodComparison:
    query: str
    cosine: list[ScoredChunk]
    euclidean: list[ScoredChunk]


class DualMethodRetriever:
    """
    Retrieves prompt-engineering chunks using two similarity methods:

    - Cosine similarity (primary — used for answers)
    - Euclidean distance (comparison — often ranks chunks differently)
    """

    def __init__(
        self,
        index: QdrantIndex,
        embedding_client: OllamaEmbeddingClient,
        vector_store: VectorStore,
        default_method: SimilarityMethod = SimilarityMethod.cosine,
    ) -> None:
        self.index = index
        self.embedding_client = embedding_client
        self.vector_store = vector_store
        self.default_method = default_method

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        method: SimilarityMethod | None = None,
    ) -> RetrievalResult:
        method = method or self.default_method
        query_vector = self.embedding_client.embed(query)
        if not query_vector:
            return RetrievalResult(chunks=[], score=0.0, method=method)

        if self.vector_store.ensure_loaded():
            hits = self._search_in_memory(query_vector, top_k, method)
            chunks = [hit.document for hit in hits]
            score = hits[0].score if hits else 0.0
            return RetrievalResult(chunks=chunks, score=score, method=method)

        # Fallback when the index exists in Qdrant but the in-memory cache is empty.
        qdrant_hits = self.index.search(query_vector, top_k)
        chunks = [hit.document for hit in qdrant_hits]
        score = qdrant_hits[0].score if qdrant_hits else 0.0
        return RetrievalResult(chunks=chunks, score=score, method=SimilarityMethod.cosine)

    def compare_methods(self, query: str, top_k: int = 5) -> MethodComparison:
        query_vector = self.embedding_client.embed(query)
        if not query_vector:
            return MethodComparison(query=query, cosine=[], euclidean=[])

        if not self.vector_store.ensure_loaded():
            cosine_hits = [
                ScoredChunk(
                    document=h.document,
                    score=h.score,
                    raw_score=h.score,
                    method=SimilarityMethod.cosine,
                )
                for h in self.index.search(query_vector, top_k)
            ]
            return MethodComparison(query=query, cosine=cosine_hits, euclidean=[])

        return MethodComparison(
            query=query,
            cosine=self._search_in_memory(query_vector, top_k, SimilarityMethod.cosine),
            euclidean=self._search_in_memory(query_vector, top_k, SimilarityMethod.euclidean),
        )

    def _search_in_memory(
        self,
        query_vector: list[float],
        top_k: int,
        method: SimilarityMethod,
    ) -> list[ScoredChunk]:
        query_np = np.array(query_vector, dtype=np.float32)
        doc_matrix = self.vector_store.matrix()
        documents = self.vector_store.documents()

        if doc_matrix.size == 0 or not documents:
            return []

        if method == SimilarityMethod.cosine:
            scores = cosine_similarity(query_np, doc_matrix)
        else:
            scores = euclidean_distance(query_np, doc_matrix)

        indices, top_scores = rank_documents(scores, method, top_k)
        hits: list[ScoredChunk] = []
        for idx, score in zip(indices, top_scores):
            raw = float(score)
            display_score = raw
            if method == SimilarityMethod.euclidean:
                display_score = float(1.0 / (1.0 + raw))
            hits.append(
                ScoredChunk(
                    document=documents[int(idx)],
                    score=display_score,
                    raw_score=raw,
                    method=method,
                )
            )
        return hits

    def invalidate_cache(self) -> None:
        self.vector_store.invalidate()


# Backward-compatible alias used in earlier drafts of this project.
HybridRetriever = DualMethodRetriever
