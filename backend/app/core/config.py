from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "dev"
    data_root: Path = Path("data")
    min_retrieval_score: float = 0.12
    chunk_size: int = 1100
    chunk_overlap: int = 100
    top_k_default: int = 5
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    embedding_model: str = "nomic-embed-text"
    ollama_timeout_seconds: int = 45
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "prompt_rag_knowledge"
    qdrant_distance: str = "euclid"
    index_batch_size: int = 64
    reindex_on_start: bool = False

    model_config = SettingsConfigDict(env_prefix="RAG_", extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
