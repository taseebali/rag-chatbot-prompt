"""
Ingestion pipeline + bulk-index CLI (merged into one module).

Import : from app.ingestion.pipeline import IngestionPipeline
Script : python -m app.ingestion.pipeline [--input dir …] [--manifest path]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Callable

from app.core.config import Settings, get_settings
from app.ingestion.chunker import chunk_document
from app.ingestion.loaders import load_html, load_image, load_media, load_pdf, load_slides
from app.models.schemas import (
    IngestRequest, IngestResponse, IngestSource,
    KnowledgeDocument, SourceType,
)
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.indexer import QdrantIndex


# ---------------------------------------------------------------------------
# Supported file extensions for bulk scanning
# ---------------------------------------------------------------------------

SUPPORTED_SUFFIXES: dict[str, SourceType] = {
    ".pdf":  SourceType.pdf,
    ".pptx": SourceType.slides,
    ".mp3":  SourceType.audio,
    ".wav":  SourceType.audio,
    ".m4a":  SourceType.audio,
    ".mp4":  SourceType.video,
    ".mov":  SourceType.video,
    ".m4v":  SourceType.video,
    ".webm": SourceType.video,
    ".mkv":  SourceType.video,
    ".txt":  SourceType.text,
    # Images — described via Ollama vision (llava) or Pillow metadata fallback
    ".jpg":  SourceType.image,
    ".jpeg": SourceType.image,
    ".png":  SourceType.image,
    ".gif":  SourceType.image,
    ".webp": SourceType.image,
    ".bmp":  SourceType.image,
    # HTML pages (local files; live URLs are handled via /ingest/url)
    ".html": SourceType.web,
    ".htm":  SourceType.web,
}

_MEDIA_SUFFIXES = {ext for ext, st in SUPPORTED_SUFFIXES.items() if st in {SourceType.video, SourceType.audio}}
_SKIP_NAMES = {".ds_store", ".index_manifest.json"}


# ---------------------------------------------------------------------------
# IngestionPipeline
# ---------------------------------------------------------------------------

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
        discovered = parsed = 0

        for source in request.sources:
            is_url = source.path.startswith(("http://", "https://"))
            if not is_url and not Path(source.path).exists():
                warnings.append(f"Source not found: {source.path}")
                continue

            try:
                docs = self._load(source.path, source.source_type, source.title)
            except Exception as exc:
                warnings.append(f"Failed to load {source.path}: {exc}")
                continue

            discovered += 1
            parsed += len(docs)
            for doc in docs:
                doc.metadata.update(source.metadata)
                chunks = list(chunk_document(doc, chunk_size, chunk_overlap))
                all_chunks.extend(chunks if chunks else [doc])

        indexed, embedded, failed = self._embed_and_upsert(all_chunks, warnings, progress_hook)
        if indexed > 0 and self.on_index_updated:
            self.on_index_updated()

        return IngestResponse(
            ingested_sources=len(request.sources),
            discovered_documents=discovered,
            parsed_documents=parsed,
            created_chunks=len(all_chunks),
            embedded_chunks=embedded,
            indexed_chunks=indexed,
            skipped_chunks=max(0, len(all_chunks) - embedded),
            failed_chunks=failed,
            warnings=warnings,
        )

    def _load(self, path: str, source_type: SourceType, title: str | None) -> list[KnowledgeDocument]:
        if source_type == SourceType.pdf:
            return load_pdf(path, title=title)
        if source_type == SourceType.slides:
            return load_slides(path, title=title)
        if source_type in {SourceType.video, SourceType.audio}:
            return load_media(
                path, source_type=source_type, title=title,
                whisper_model=self.settings.whisper_model,
                whisper_device=self.settings.whisper_device,
                enable_transcription=self.settings.enable_video_transcription,
            )
        if source_type == SourceType.image:
            return load_image(
                path, title=title,
                ollama_base_url=self.settings.ollama_base_url,
                vision_model=self.settings.vision_model,
                timeout_seconds=self.settings.ollama_timeout_seconds,
            )
        if source_type == SourceType.web:
            return load_html(path, title=title)

        # Plain text fallback
        return [KnowledgeDocument(
            doc_id=Path(path).stem,
            source_type=source_type,
            source_uri=path,
            title=title or Path(path).stem,
            content=Path(path).read_text(encoding="utf-8", errors="ignore"),
            metadata={},
        )]

    def _embed_and_upsert(
        self,
        chunks: list[KnowledgeDocument],
        warnings: list[str],
        progress_hook: Callable[[str], None] | None,
    ) -> tuple[int, int, int]:
        embedded = failed = indexed = 0
        batch_size = self.settings.index_batch_size
        total = (len(chunks) + batch_size - 1) // batch_size

        for n, start in enumerate(range(0, len(chunks), batch_size), start=1):
            batch = chunks[start:start + batch_size]
            if progress_hook:
                progress_hook(f"Embedding batch {n}/{total} "
                              f"(chunks {start + 1}–{start + len(batch)} of {len(chunks)})")

            pairs: list[tuple[KnowledgeDocument, list[float]]] = []
            for doc in batch:
                try:
                    vec = self.embedding_client.embed(doc.content)
                    if vec:
                        if embedded == 0:
                            self.index.ensure_collection(vector_size=len(vec))
                        pairs.append((doc, vec))
                        embedded += 1
                except Exception as exc:
                    failed += 1
                    warnings.append(f"Embedding failed for {doc.doc_id}: {exc}")

            indexed += self.index.upsert_chunks(pairs)

        return indexed, embedded, failed


# ---------------------------------------------------------------------------
# Bulk-index CLI  — python -m app.ingestion.pipeline
# ---------------------------------------------------------------------------

def _file_sig(path: Path) -> str:
    d = hashlib.sha256()
    d.update(str(path.stat().st_mtime_ns).encode())
    d.update(str(path.stat().st_size).encode())
    return d.hexdigest()


def _load_manifest(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_manifest(path: Path, manifest: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def _is_whisper_sidecar(path: Path) -> bool:
    """Skip .txt files that are cached Whisper transcripts."""
    if path.suffix.lower() != ".txt":
        return False
    return any((path.parent / f"{path.stem}{ext}").exists() for ext in _MEDIA_SUFFIXES)


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Bulk index documents into Qdrant.")
    parser.add_argument("--input", nargs="*", default=None,
                        help="Folders to scan (default: RAG_DATA_DIRS).")
    parser.add_argument("--manifest", default="data/.index_manifest.json",
                        help="Incremental indexing state file.")
    args = parser.parse_args()

    from qdrant_client import QdrantClient
    qdrant = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    index = QdrantIndex(client=qdrant, collection_name=settings.qdrant_collection)
    embedder = OllamaEmbeddingClient(
        base_url=settings.ollama_base_url,
        model=settings.embedding_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    pipeline = IngestionPipeline(settings=settings, index=index, embedding_client=embedder)

    input_dirs = [Path(p) for p in args.input] if args.input else settings.resolved_data_dirs()
    input_dirs = [d for d in input_dirs if d.exists()]
    if not input_dirs:
        print("No input directories found. Create data/pdfs, data/html, etc.")
        return

    manifest_path = Path(args.manifest)
    manifest = _load_manifest(manifest_path)

    all_paths: list[Path] = []
    for d in input_dirs:
        print(f"Scanning: {d.resolve()}")
        all_paths.extend(p for p in d.rglob("*") if p.is_file())
    print(f"Discovered {len(all_paths)} files across {len(input_dirs)} folder(s).")

    sources: list[IngestSource] = []
    for path in all_paths:
        if path.name.lower() in _SKIP_NAMES or path.name.startswith("."):
            continue
        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES or _is_whisper_sidecar(path):
            continue
        key = str(path.resolve())
        sig = _file_sig(path)
        if manifest.get(key) == sig:
            continue
        sources.append(IngestSource(path=str(path), source_type=SUPPORTED_SUFFIXES[suffix]))
        manifest[key] = sig

    if not sources:
        print("No new or changed files. Index is up to date.")
        return

    counts = {st.value: sum(1 for s in sources if s.source_type == st) for st in SourceType}
    print("Indexing: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v))

    result = pipeline.ingest(IngestRequest(sources=sources), progress_hook=print)
    _save_manifest(manifest_path, manifest)

    print(f"\nDone — chunks={result.created_chunks}, embedded={result.embedded_chunks}, "
          f"indexed={result.indexed_chunks}, failed={result.failed_chunks}")
    for w in result.warnings:
        print(f"  warning: {w}")


if __name__ == "__main__":
    main()
