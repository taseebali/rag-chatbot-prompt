from pathlib import Path

from app.core.logging import get_logger
from app.models.schemas import KnowledgeDocument, SourceType

logger = get_logger(__name__)


def load_slides(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".pptx":
        return _load_pptx(file_path, title=title)
    if suffix == ".pdf":
        from app.ingestion.loaders.pdf_loader import load_pdf

        docs = load_pdf(str(file_path), title=title)
        for doc in docs:
            doc.source_type = SourceType.slides
        return docs

    text = file_path.read_text(encoding="utf-8", errors="ignore")
    return [
        KnowledgeDocument(
            doc_id=file_path.stem,
            source_type=SourceType.slides,
            source_uri=str(file_path),
            title=title or file_path.stem,
            content=text,
            metadata={},
        )
    ]


def _load_pptx(file_path: Path, title: str | None = None) -> list[KnowledgeDocument]:
    docs: list[KnowledgeDocument] = []
    try:
        from pptx import Presentation  # type: ignore

        presentation = Presentation(str(file_path))
        for idx, slide in enumerate(presentation.slides, start=1):
            bits: list[str] = []
            for shape in slide.shapes:
                text = getattr(shape, "text", "")
                if text:
                    bits.append(text.strip())
            content = "\n".join([b for b in bits if b]).strip()
            if not content:
                continue
            docs.append(
                KnowledgeDocument(
                    doc_id=f"{file_path.stem}-slide-{idx}",
                    source_type=SourceType.slides,
                    source_uri=str(file_path),
                    title=title or file_path.stem,
                    section=f"slide-{idx}",
                    timestamp_or_page=str(idx),
                    content=content,
                    metadata={"slide": idx},
                )
            )
        if docs:
            logger.info(f"Loaded PowerPoint {file_path.name} with {len(docs)} slides")
            return docs
    except Exception as exc:
        logger.warning(f"PowerPoint parsing failed for {file_path.name}, falling back to text mode: {exc}")

    text = file_path.read_text(encoding="utf-8", errors="ignore")
    return [
        KnowledgeDocument(
            doc_id=file_path.stem,
            source_type=SourceType.slides,
            source_uri=str(file_path),
            title=title or file_path.stem,
            content=text,
            metadata={},
        )
    ]
