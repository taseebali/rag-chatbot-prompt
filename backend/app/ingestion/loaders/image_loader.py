from pathlib import Path

from app.core.logging import get_logger
from app.models.schemas import KnowledgeDocument, SourceType

logger = get_logger(__name__)


def load_image(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    sidecar = file_path.with_suffix(".txt")
    text = ""

    if sidecar.exists():
        text = sidecar.read_text(encoding="utf-8", errors="ignore").strip()
    else:
        text = _try_ocr(file_path)

    if not text:
        logger.warning(f"No text extracted for image {file_path.name}")
        return []

    return [
        KnowledgeDocument(
            doc_id=file_path.stem,
            source_type=SourceType.image,
            source_uri=str(file_path),
            title=title or file_path.stem,
            content=text,
            metadata={},
        )
    ]


def _try_ocr(file_path: Path) -> str:
    try:
        from PIL import Image  # type: ignore
        import pytesseract  # type: ignore

        with Image.open(file_path) as img:
            return pytesseract.image_to_string(img).strip()
    except Exception as exc:
        logger.warning(f"OCR failed for {file_path.name}: {exc}")
        return ""
