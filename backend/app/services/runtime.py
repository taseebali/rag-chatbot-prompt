from functools import lru_cache

from qdrant_client import QdrantClient

from app.core.config import get_settings
from app.domain.guards import DomainGuard
from app.generation.answerer import GroundedAnswerGenerator
from app.ingestion.pipeline import IngestionPipeline
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.indexer import QdrantIndex
from app.retrieval.retriever import DualMethodRetriever
from app.retrieval.vector_store import VectorStore


class RuntimeContainer:
    def __init__(self) -> None:
        settings = get_settings()
        qdrant_client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
        )
        index = QdrantIndex(
            client=qdrant_client,
            collection_name=settings.qdrant_collection,
        )
        embedding_client = OllamaEmbeddingClient(
            base_url=settings.ollama_base_url,
            model=settings.embedding_model,
            timeout_seconds=settings.ollama_timeout_seconds,
        )
        vector_store = VectorStore(
            client=qdrant_client,
            collection_name=settings.qdrant_collection,
        )

        self.guard = DomainGuard()
        self.retriever = DualMethodRetriever(
            index=index,
            embedding_client=embedding_client,
            vector_store=vector_store,
        )
        self.answerer = GroundedAnswerGenerator(
            min_retrieval_score=settings.min_retrieval_score,
            ollama_base_url=settings.ollama_base_url,
            ollama_model=settings.ollama_model,
            ollama_timeout_seconds=settings.ollama_timeout_seconds,
        )
        self.ingestion_pipeline = IngestionPipeline(
            settings=settings,
            index=index,
            embedding_client=embedding_client,
            on_index_updated=vector_store.invalidate,
        )


@lru_cache(maxsize=1)
def get_runtime() -> RuntimeContainer:
    return RuntimeContainer()
