from pathlib import Path

from app.core.logging import get_logger
from app.models.schemas import KnowledgeDocument, SourceType

logger = get_logger(__name__)


def load_pdf(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    text = ""
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(file_path))
        pages: list[KnowledgeDocument] = []
        for idx, page in enumerate(reader.pages, start=1):
            content = (page.extract_text() or "").strip()
            if not content:
                continue
            pages.append(
                KnowledgeDocument(
                    doc_id=f"{file_path.stem}-page-{idx}",
                    source_type=SourceType.pdf,
                    source_uri=str(file_path),
                    title=title or file_path.stem,
                    section=f"page-{idx}",
                    timestamp_or_page=str(idx),
                    content=content,
                    metadata={"page": idx},
                )
            )
        logger.info(f"Loaded PDF {file_path.name} with {len(pages)} pages")
        return pages
    except Exception as exc:
        logger.warning(f"PDF parsing failed for {file_path.name}, falling back to text mode: {exc}")
        text = file_path.read_text(encoding="utf-8", errors="ignore")

    return [
        KnowledgeDocument(
            doc_id=file_path.stem,
            source_type=SourceType.pdf,
            source_uri=str(file_path),
            title=title or file_path.stem,
            content=text,
            metadata={},
        )
    ]
