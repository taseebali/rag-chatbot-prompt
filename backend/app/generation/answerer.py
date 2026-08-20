"""
Grounded answer generation and source citations — merged into one module.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import httpx

from app.models.schemas import ChatResponse, Citation, KnowledgeDocument, SourceType


# ---------------------------------------------------------------------------
# Citation helpers
# ---------------------------------------------------------------------------

def document_name(chunk: KnowledgeDocument) -> str:
    name = Path(chunk.source_uri).name
    return name if name else (chunk.title or chunk.source_uri)


def build_citations(chunks: list[KnowledgeDocument]) -> list[Citation]:
    """One Citation per source file, listing all referenced locators."""
    by_source: dict[str, list[KnowledgeDocument]] = defaultdict(list)
    for chunk in chunks:
        by_source[chunk.source_uri].append(chunk)

    citations: list[Citation] = []
    for uri in sorted(by_source):
        group = by_source[uri]
        first = group[0]
        locators = sorted(
            {c.timestamp_or_page or c.section or "section" for c in group},
            key=lambda x: (int("".join(ch for ch in x if ch.isdigit()) or "0"), x),
        )
        citations.append(Citation(
            doc_id=first.doc_id,
            source_uri=uri,
            document_name=document_name(first),
            source_type=first.source_type,
            title=first.title or document_name(first),
            locator=", ".join(locators),
            snippet=first.content[:220].strip(),
            chunks_used=len(group),
        ))
    return citations


def format_sources_footer(citations: list[Citation]) -> str:
    if not citations:
        return ""
    lines = ["", "---", "Sources:", ""]
    for i, c in enumerate(citations, start=1):
        kind = c.source_type.value if c.source_type else "document"
        lines.append(f"{i}. [{kind}] {c.document_name}{_locator_suffix(c)}")
        lines.append(f"   {c.source_uri}")
    return "\n".join(lines)


def _locator_suffix(c: Citation) -> str:
    if not c.locator:
        return ""
    if c.source_type in {SourceType.video, SourceType.audio}:
        return f" — timestamps: {c.locator}"
    if c.source_type == SourceType.image:
        return f" — image: {c.locator}"
    return f" — {c.locator}"


# ---------------------------------------------------------------------------
# Answer generation
# ---------------------------------------------------------------------------

class GroundedAnswerGenerator:
    def __init__(
        self,
        min_retrieval_score: float,
        ollama_base_url: str,
        ollama_model: str,
        ollama_timeout_seconds: int = 45,
    ) -> None:
        self.min_score = min_retrieval_score
        self.base_url = ollama_base_url.rstrip("/")
        self.model = ollama_model
        self.timeout = ollama_timeout_seconds

    def generate(
        self,
        query: str,
        retrieved_chunks: list[KnowledgeDocument],
        retrieval_score: float,
    ) -> ChatResponse:
        if not retrieved_chunks or retrieval_score < self.min_score:
            return ChatResponse(
                answer=(
                    "I do not have enough supporting evidence in the indexed "
                    "prompt-engineering knowledge base to answer this reliably."
                ),
                citations=[],
                grounded=False,
                abstained=True,
            )

        citations = build_citations(retrieved_chunks)
        body = self._call_ollama(query, retrieved_chunks, citations)
        return ChatResponse(
            answer=body + format_sources_footer(citations),
            citations=citations,
            grounded=True,
            abstained=False,
        )

    def _call_ollama(
        self, query: str, chunks: list[KnowledgeDocument], citations: list[Citation]
    ) -> str:
        prompt = _build_prompt(query, chunks, citations)
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/api/generate",
                    json={"model": self.model, "prompt": prompt, "stream": False},
                )
                resp.raise_for_status()
                text = (resp.json().get("response") or "").strip()
                if text:
                    return text
        except Exception:
            pass
        return _fallback_answer(query, chunks, citations)


def _build_prompt(
    query: str, chunks: list[KnowledgeDocument], citations: list[Citation]
) -> str:
    evidence = "\n\n".join(
        f"[{i}] {document_name(c)} ({c.timestamp_or_page or c.section or 'section'})\n{c.content.strip()}"
        for i, c in enumerate(chunks[:6], start=1)
    )
    source_list = "\n".join(
        f"- [{i}] {c.document_name} ({c.locator})"
        for i, c in enumerate(citations, start=1)
    )
    return (
        "You are a prompt engineering assistant.\n"
        "Answer ONLY using the provided evidence.\n"
        "Cite sources by number in brackets, e.g. [1].\n"
        "If evidence is insufficient, say so explicitly.\n"
        "Keep the response concise and practical.\n"
        "Do NOT list sources — they will be appended automatically.\n\n"
        f"User question:\n{query}\n\n"
        f"Available sources:\n{source_list}\n\n"
        f"Evidence:\n{evidence}"
    )


def _fallback_answer(
    query: str, chunks: list[KnowledgeDocument], citations: list[Citation]
) -> str:
    lines = [f"Based on the retrieved materials, here is a grounded answer to '{query}':"]
    for chunk in chunks[:3]:
        loc = chunk.timestamp_or_page or chunk.section or "section"
        lines.append(f"- {document_name(chunk)} ({loc}): {chunk.content[:180].strip()}")
    lines.append("\nThe response is constrained to retrieved evidence only.")
    return "\n".join(lines)
