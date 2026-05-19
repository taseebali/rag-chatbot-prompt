import httpx

from app.core.logging import get_logger
from app.models.schemas import ChatResponse, Citation, KnowledgeDocument

logger = get_logger(__name__)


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

        citations = [
            Citation(
                doc_id=chunk.doc_id,
                source_uri=chunk.source_uri,
                title=chunk.title,
                locator=chunk.timestamp_or_page or chunk.section,
                snippet=chunk.content[:220].strip(),
            )
            for chunk in retrieved_chunks[:4]
        ]
        answer = self._generate_with_ollama(query, retrieved_chunks)
        return ChatResponse(
            answer=answer,
            citations=citations,
            grounded=True,
            abstained=False,
        )

    def _generate_with_ollama(
        self, query: str, chunks: list[KnowledgeDocument]
    ) -> str:
        prompt = _build_grounded_prompt(query, chunks)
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
        except Exception as exc:
            logger.warning(f"Ollama generation failed, falling back to composed answer: {exc}")
        return _compose_grounded_answer(query, chunks)


def _compose_grounded_answer(query: str, chunks: list[KnowledgeDocument]) -> str:
    focus = chunks[:3]
    evidence_lines = []
    for chunk in focus:
        source = chunk.title or chunk.source_uri
        locator = chunk.timestamp_or_page or chunk.section or "section"
        evidence_lines.append(f"- {source} ({locator}): {chunk.content[:180].strip()}")

    return (
        f"Based on the retrieved prompt-engineering materials, here is a grounded answer "
        f"to '{query}':\n"
        + "\n".join(evidence_lines)
        + "\n\nThe response is constrained to retrieved evidence only."
    )


def _build_grounded_prompt(query: str, chunks: list[KnowledgeDocument]) -> str:
    evidence = []
    for idx, chunk in enumerate(chunks[:6], start=1):
        source = chunk.title or chunk.source_uri
        locator = chunk.timestamp_or_page or chunk.section or "section"
        evidence.append(f"[{idx}] {source} ({locator})\n{chunk.content.strip()}")

    return (
        "You are a prompt engineering assistant.\n"
        "Answer ONLY using the provided evidence.\n"
        "If evidence is insufficient, say so explicitly.\n"
        "Keep response concise and practical.\n\n"
        f"User question:\n{query}\n\n"
        "Evidence:\n"
        + "\n\n".join(evidence)
    )
