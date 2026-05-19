import httpx

from app.generation.citations import (
    build_citations,
    document_name,
    format_sources_footer,
)
from app.models.schemas import ChatResponse, Citation, KnowledgeDocument


class GroundedAnswerGenerator:
    def __init__(
        self,
        min_retrieval_score: float,
        ollama_base_url: str,
        ollama_model: str,
        ollama_timeout_seconds: int = 45,
    ) -> None:
        self.min_retrieval_score = min_retrieval_score
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.ollama_model = ollama_model
        self.ollama_timeout_seconds = ollama_timeout_seconds

    def generate(
        self,
        query: str,
        retrieved_chunks: list[KnowledgeDocument],
        retrieval_score: float,
    ) -> ChatResponse:
        if not retrieved_chunks or retrieval_score < self.min_retrieval_score:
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
        answer_body = self._generate_with_ollama(query, retrieved_chunks, citations)
        answer_with_sources = answer_body + format_sources_footer(citations)

        return ChatResponse(
            answer=answer_with_sources,
            citations=citations,
            grounded=True,
            abstained=False,
        )

    def _generate_with_ollama(
        self,
        query: str,
        chunks: list[KnowledgeDocument],
        citations: list[Citation],
    ) -> str:
        prompt = _build_grounded_prompt(query, chunks, citations)
        try:
            with httpx.Client(timeout=self.ollama_timeout_seconds) as client:
                response = client.post(
                    f"{self.ollama_base_url}/api/generate",
                    json={
                        "model": self.ollama_model,
                        "prompt": prompt,
                        "stream": False,
                    },
                )
                response.raise_for_status()
                payload = response.json()
                text = (payload.get("response") or "").strip()
                if text:
                    return text
        except Exception:
            pass
        return _compose_grounded_answer(query, chunks, citations)


def _compose_grounded_answer(
    query: str,
    chunks: list[KnowledgeDocument],
    citations: list[Citation],
) -> str:
    focus = chunks[:3]
    evidence_lines = []
    for chunk in focus:
        source = document_name(chunk)
        locator = chunk.timestamp_or_page or chunk.section or "section"
        evidence_lines.append(f"- {source} ({locator}): {chunk.content[:180].strip()}")

    return (
        f"Based on the retrieved prompt-engineering materials, here is a grounded answer "
        f"to '{query}':\n"
        + "\n".join(evidence_lines)
        + "\n\nThe response is constrained to retrieved evidence only."
    )


def _build_grounded_prompt(
    query: str,
    chunks: list[KnowledgeDocument],
    citations: list[Citation],
) -> str:
    evidence = []
    for idx, chunk in enumerate(chunks[:6], start=1):
        source = document_name(chunk)
        locator = chunk.timestamp_or_page or chunk.section or "section"
        evidence.append(f"[{idx}] {source} ({locator})\n{chunk.content.strip()}")

    source_list = "\n".join(
        f"- [{i}] {c.document_name} ({c.locator})"
        for i, c in enumerate(citations, start=1)
    )

    return (
        "You are a prompt engineering assistant.\n"
        "Answer ONLY using the provided evidence.\n"
        "When you use a fact, reference the source number in brackets, e.g. [1].\n"
        "If evidence is insufficient, say so explicitly.\n"
        "Keep response concise and practical.\n"
        "Do NOT list sources at the end — they will be appended automatically.\n\n"
        f"User question:\n{query}\n\n"
        "Available source documents:\n"
        f"{source_list}\n\n"
        "Evidence excerpts:\n"
        + "\n\n".join(evidence)
    )
