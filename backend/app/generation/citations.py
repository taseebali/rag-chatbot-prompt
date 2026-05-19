from collections import defaultdict
from pathlib import Path

from app.models.schemas import Citation, KnowledgeDocument, SourceType


def document_name(chunk: KnowledgeDocument) -> str:
    """Human-readable file name, e.g. `2401.14423v4.pdf`."""
    path_name = Path(chunk.source_uri).name
    if path_name:
        return path_name
    return chunk.title or chunk.source_uri


def build_citations(chunks: list[KnowledgeDocument]) -> list[Citation]:
    """Group retrieved chunks by source file (one entry per document)."""
    by_source: dict[str, list[KnowledgeDocument]] = defaultdict(list)
    for chunk in chunks:
        by_source[chunk.source_uri].append(chunk)

    citations: list[Citation] = []
    for source_uri in sorted(by_source.keys()):
        group = by_source[source_uri]
        first = group[0]
        locators = sorted(
            {
                chunk.timestamp_or_page or chunk.section or "section"
                for chunk in group
            },
            key=lambda x: (_page_sort_key(x), x),
        )
        citations.append(
            Citation(
                doc_id=first.doc_id,
                source_uri=source_uri,
                document_name=document_name(first),
                source_type=first.source_type,
                title=first.title or document_name(first),
                locator=", ".join(locators),
                snippet=first.content[:220].strip(),
                chunks_used=len(group),
            )
        )
    return citations


def format_sources_footer(citations: list[Citation]) -> str:
    """Append this block to the LLM answer so sources are always visible."""
    if not citations:
        return ""

    lines = [
        "",
        "---",
        "Retrieved from the following documents:",
        "",
    ]
    for index, citation in enumerate(citations, start=1):
        locator = _format_locator(citation)
        kind = citation.source_type.value if citation.source_type else "document"
        lines.append(f"{index}. [{kind}] {citation.document_name}{locator}")
        lines.append(f"   Path: {citation.source_uri}")
    return "\n".join(lines)


def _format_locator(citation: Citation) -> str:
    if not citation.locator:
        return ""
    if citation.source_type == SourceType.video:
        return f" — timestamps: {citation.locator}"
    if citation.source_type == SourceType.audio:
        return f" — timestamps: {citation.locator}"
    return f" — {citation.locator}"


def _page_sort_key(locator: str) -> int:
    digits = "".join(ch for ch in locator if ch.isdigit())
    return int(digits) if digits else 0
