from pathlib import Path

from app.models.schemas import KnowledgeDocument, SourceType


def load_media_transcript(
    path: str,
    source_type: SourceType,
    title: str | None = None,
) -> list[KnowledgeDocument]:
    file_path = Path(path)
    transcript_path = _resolve_transcript_path(file_path)

    if transcript_path.exists():
        text = transcript_path.read_text(encoding="utf-8", errors="ignore")
    else:
        text = file_path.read_text(encoding="utf-8", errors="ignore")

    segments = _segment_transcript(text, file_path.stem)
    if segments:
        return [
            KnowledgeDocument(
                doc_id=segment["doc_id"],
                source_type=source_type,
                source_uri=str(file_path),
                title=title or file_path.stem,
                section=segment["section"],
                timestamp_or_page=segment["timestamp"],
                content=segment["content"],
                metadata={"timestamp": segment["timestamp"]},
            )
            for segment in segments
        ]

    return [
        KnowledgeDocument(
            doc_id=file_path.stem,
            source_type=source_type,
            source_uri=str(file_path),
            title=title or file_path.stem,
            content=text,
            metadata={},
        )
    ]


def _resolve_transcript_path(media_path: Path) -> Path:
    return media_path.with_suffix(".txt")


def _segment_transcript(text: str, stem: str) -> list[dict[str, str]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    segments: list[dict[str, str]] = []
    for idx, line in enumerate(lines):
        if "]" in line and line.startswith("["):
            timestamp, _, content = line.partition("]")
            ts = timestamp[1:].strip()
            content = content.strip()
            if content:
                segments.append(
                    {
                        "doc_id": f"{stem}-segment-{idx}",
                        "section": f"segment-{idx}",
                        "timestamp": ts,
                        "content": content,
                    }
                )
    return segments
