from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    pdf = "pdf"
    slides = "slides"
    video = "video"
    audio = "audio"
    text = "text"
    image = "image"
    web = "web"


class KnowledgeDocument(BaseModel):
    doc_id: str
    source_type: SourceType
    source_uri: str
    title: str | None = None
    section: str | None = None
    timestamp_or_page: str | None = None
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    doc_id: str
    source_uri: str
    document_name: str
    source_type: SourceType = SourceType.text
    title: str | None = None
    locator: str | None = None
    snippet: str
    chunks_used: int = 1


class IngestSource(BaseModel):
    path: str
    source_type: SourceType
    title: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    sources: list[IngestSource]
    chunk_size: int | None = None
    chunk_overlap: int | None = None


class IngestResponse(BaseModel):
    ingested_sources: int
    discovered_documents: int = 0
    parsed_documents: int = 0
    created_chunks: int
    embedded_chunks: int = 0
    indexed_chunks: int
    skipped_chunks: int = 0
    failed_chunks: int = 0
    warnings: list[str] = Field(default_factory=list)


class SimilarityMethod(str, Enum):
    cosine = "cosine"
    euclidean = "euclidean"


class ChatRequest(BaseModel):
    query: str
    top_k: int = 5
    method: SimilarityMethod = SimilarityMethod.cosine


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    grounded: bool
    abstained: bool = False
    retrieval_method: SimilarityMethod = SimilarityMethod.cosine


class RetrievalHit(BaseModel):
    doc_id: str
    title: str | None = None
    source_uri: str
    locator: str | None = None
    snippet: str
    score: float
    raw_score: float
    method: SimilarityMethod


class CompareRequest(BaseModel):
    query: str
    top_k: int = 5


class CompareResponse(BaseModel):
    query: str
    cosine: list[RetrievalHit]
    euclidean: list[RetrievalHit]
    overlap_doc_ids: list[str]
    note: str
