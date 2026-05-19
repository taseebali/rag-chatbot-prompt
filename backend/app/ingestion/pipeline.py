from pathlib import Path
from typing import Callable

from app.core.config import Settings
from app.ingestion.chunker import chunk_document
from app.ingestion.loaders.media_transcript_loader import load_media_transcript
from app.ingestion.loaders.pdf_loader import load_pdf
from app.ingestion.loaders.slides_loader import load_slides
from app.models.schemas import IngestRequest, IngestResponse, KnowledgeDocument, SourceType
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.indexer import QdrantIndex


class IngestionPipeline:
    def __init__(
        self,
        settings: Settings,
        index: QdrantIndex,
        embedding_client: OllamaEmbeddingClient,
        on_index_updated: Callable[[], None] | None = None,
    ) -> None:
        self.settings = settings
        self.index = index
        self.embedding_client = embedding_client
        self.on_index_updated = on_index_updated

    def ingest(
        self,
        request: IngestRequest,
        progress_hook: Callable[[str], None] | None = None,
    ) -> IngestResponse:
        chunk_size = request.chunk_size or self.settings.chunk_size
        chunk_overlap = request.chunk_overlap or self.settings.chunk_overlap

        all_chunks: list[KnowledgeDocument] = []
        warnings: list[str] = []
        discovered_documents = 0
        parsed_documents = 0

        for source in request.sources:
            path = Path(source.path)
            if not path.exists():
                warnings.append(f"Source not found: {source.path}")
                continue

            try:
                docs = self._load_source(source.path, source.source_type, source.title)
            except Exception as exc:
                warnings.append(f"Failed to load {source.path}: {exc}")
                continue
            discovered_documents += 1
            parsed_documents += len(docs)
            for doc in docs:
                doc.metadata.update(source.metadata)
                chunks = list(
                    chunk_document(
                        document=doc,
                        chunk_size=chunk_size,
                        chunk_overlap=chunk_overlap,
                    )
                )
                all_chunks.extend(chunks if chunks else [doc])

        indexed, embedded_chunks, failed_chunks = self._embed_and_upsert(
            all_chunks,
            warnings,
            progress_hook=progress_hook,
        )
        skipped_chunks = max(0, len(all_chunks) - embedded_chunks)
        if indexed > 0 and self.on_index_updated:
            self.on_index_updated()
        return IngestResponse(
            ingested_sources=len(request.sources),
            discovered_documents=discovered_documents,
            parsed_documents=parsed_documents,
            created_chunks=len(all_chunks),
            embedded_chunks=embedded_chunks,
            indexed_chunks=indexed,
            skipped_chunks=skipped_chunks,
            failed_chunks=failed_chunks,
            warnings=warnings,
        )

    def _load_source(
        self,
        path: str,
        source_type: SourceType,
        title: str | None,
    ) -> list[KnowledgeDocument]:
        if source_type == SourceType.pdf:
            return load_pdf(path, title=title)
        if source_type == SourceType.slides:
            return load_slides(path, title=title)
        if source_type in {SourceType.video, SourceType.audio}:
            return load_media_transcript(
                path,
                source_type=source_type,
                title=title,
                whisper_model=self.settings.whisper_model,
                whisper_device=self.settings.whisper_device,
                enable_transcription=self.settings.enable_video_transcription,
            )

        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        return [
            KnowledgeDocument(
                doc_id=Path(path).stem,
                source_type=source_type,
                source_uri=path,
                title=title or Path(path).stem,
                content=text,
                metadata={},
            )
        ]

    def _embed_and_upsert(
        self,
        chunks: list[KnowledgeDocument],
        warnings: list[str],
        progress_hook: Callable[[str], None] | None = None,
    ) -> tuple[int, int, int]:
        embedded_chunks = 0
        failed_chunks = 0
        indexed_chunks = 0

        total_batches = (len(chunks) + self.settings.index_batch_size - 1) // self.settings.index_batch_size
        for batch_idx, start in enumerate(range(0, len(chunks), self.settings.index_batch_size), start=1):
            batch = chunks[start : start + self.settings.index_batch_size]
            if progress_hook:
                progress_hook(
                    f"Embedding batch {batch_idx}/{total_batches} "
                    f"(chunks {start + 1}-{start + len(batch)} of {len(chunks)})"
                )
            pairs: list[tuple[KnowledgeDocument, list[float]]] = []
            for doc in batch:
                try:
                    vector = self.embedding_client.embed(doc.content)
                    if vector:
                        if embedded_chunks == 0:
                            self.index.ensure_collection(vector_size=len(vector))
                        pairs.append((doc, vector))
                        embedded_chunks += 1
                except Exception as exc:
                    failed_chunks += 1
                    warnings.append(f"Embedding failed for {doc.doc_id}: {exc}")
            upserted_now = self.index.upsert_chunks(pairs)
            indexed_chunks += upserted_now
            if progress_hook:
                progress_hook(
                    f"Finished batch {batch_idx}/{total_batches}: "
                    f"embedded_total={embedded_chunks}, upserted_total={indexed_chunks}, failed_total={failed_chunks}"
                )

        return indexed_chunks, embedded_chunks, failed_chunks
