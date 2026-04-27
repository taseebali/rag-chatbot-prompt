from dataclasses import dataclass

from app.models.schemas import KnowledgeDocument
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.indexer import QdrantIndex


@dataclass
class RetrievalResult:
    chunks: list[KnowledgeDocument]
    score: float


class HybridRetriever:
    def __init__(
        self,
        index: QdrantIndex,
        embedding_client: OllamaEmbeddingClient,
    ) -> None:
        self.index = index
        self.embedding_client = embedding_client

    def retrieve(self, query: str, top_k: int = 5) -> RetrievalResult:
        if not query.strip():
            return RetrievalResult(chunks=[], score=0.0)
        query_vector = self.embedding_client.embed(query)
        if not query_vector:
            return RetrievalResult(chunks=[], score=0.0)

        hits = self.index.search(query_vector=query_vector, top_k=top_k)
        if not hits:
            return RetrievalResult(chunks=[], score=0.0)

        avg_score = sum(hit.score for hit in hits) / len(hits)
        return RetrievalResult(
            chunks=[hit.document for hit in hits],
            score=avg_score,
        )
