from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class SourceType(str, Enum):
    pdf = "pdf"
    slides = "slides"
    video = "video"
    audio = "audio"
    text = "text"
    image = "image"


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
    title: str | None = None
    locator: str | None = None
    snippet: str


class IngestSource(BaseModel):
    path: str
    source_type: SourceType
    title: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("path cannot be empty")
        return v


class IngestRequest(BaseModel):
    sources: list[IngestSource]
    chunk_size: int | None = None
    chunk_overlap: int | None = None

    @field_validator("sources")
    @classmethod
    def validate_sources(cls, v: list) -> list:
        if not v:
            raise ValueError("sources list cannot be empty")
        return v

    @field_validator("chunk_size")
    @classmethod
    def validate_chunk_size(cls, v: int | None) -> int | None:
        if v is not None and (v < 100 or v > 10000):
            raise ValueError("chunk_size must be between 100 and 10000")
        return v

    @field_validator("chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, v: int | None) -> int | None:
        if v is not None and (v < 0 or v > 1000):
            raise ValueError("chunk_overlap must be between 0 and 1000")
        return v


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


class ChatRequest(BaseModel):
    query: str
    top_k: int = 5

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("query cannot be empty")
        if len(v) > 5000:
            raise ValueError("query cannot exceed 5000 characters")
        return v.strip()

    @field_validator("top_k")
    @classmethod
    def validate_top_k(cls, v: int) -> int:
        if v < 1 or v > 20:
            raise ValueError("top_k must be between 1 and 20")
        return v


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    grounded: bool
    abstained: bool = False
