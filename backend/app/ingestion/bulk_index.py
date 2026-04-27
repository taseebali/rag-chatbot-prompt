import argparse
import hashlib
import json
from pathlib import Path

from qdrant_client import QdrantClient

from app.core.config import get_settings
from app.ingestion.pipeline import IngestionPipeline
from app.models.schemas import IngestRequest, IngestSource, SourceType
from app.retrieval.embeddings import OllamaEmbeddingClient
from app.retrieval.indexer import QdrantIndex

SUPPORTED_SUFFIXES: dict[str, SourceType] = {
    ".pdf": SourceType.pdf,
    ".pptx": SourceType.slides,
    ".mp3": SourceType.audio,
    ".wav": SourceType.audio,
    ".mp4": SourceType.video,
    ".txt": SourceType.text,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Bulk index knowledge corpus into Qdrant.")
    parser.add_argument("--input", default="data/pdfs", help="Input directory to scan recursively.")
    parser.add_argument(
        "--manifest",
        default="data/.index_manifest.json",
        help="File path for incremental indexing state.",
    )
    args = parser.parse_args()

    settings = get_settings()
    qdrant_client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    index = QdrantIndex(client=qdrant_client, collection_name=settings.qdrant_collection)
    embedder = OllamaEmbeddingClient(
        base_url=settings.ollama_base_url,
        model=settings.embedding_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    pipeline = IngestionPipeline(settings=settings, index=index, embedding_client=embedder)

    input_dir = Path(args.input)
    manifest_path = Path(args.manifest)
    manifest = _load_manifest(manifest_path)

    if not input_dir.exists():
        print(f"Input directory not found: {input_dir}")
        return

    print(f"Scanning files under: {input_dir.resolve()}")
    all_paths = [path for path in input_dir.rglob("*") if path.is_file()]
    print(f"Discovered {len(all_paths)} files. Filtering supported types and manifest changes...")

    sources: list[IngestSource] = []
    checked_files = 0
    for path in all_paths:
        checked_files += 1
        if checked_files % 50 == 0:
            print(f"Scanned {checked_files}/{len(all_paths)} files...")
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            continue
        signature = _file_signature(path)
        key = str(path.resolve())
        if manifest.get(key) == signature:
            continue
        sources.append(IngestSource(path=str(path), source_type=SUPPORTED_SUFFIXES[suffix]))
        manifest[key] = signature

    if not sources:
        print("No changed/new files detected. Index is up to date.")
        return

    print(f"Indexing {len(sources)} changed/new source files...")
    response = pipeline.ingest(IngestRequest(sources=sources), progress_hook=print)
    _save_manifest(manifest_path, manifest)
    print(
        "Indexed sources={sources} chunks={chunks} embedded={embedded} upserted={upserted} failed={failed}".format(
            sources=response.ingested_sources,
            chunks=response.created_chunks,
            embedded=response.embedded_chunks,
            upserted=response.indexed_chunks,
            failed=response.failed_chunks,
        )
    )
    if response.warnings:
        print("Warnings:")
        for warning in response.warnings:
            print(f"- {warning}")


def _file_signature(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(str(path.stat().st_mtime_ns).encode("utf-8"))
    digest.update(str(path.stat().st_size).encode("utf-8"))
    return digest.hexdigest()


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


if __name__ == "__main__":
    main()
