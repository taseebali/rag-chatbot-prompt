from dataclasses import dataclass


PROMPT_ENGINEERING_TERMS = {
    "prompt",
    "chain-of-thought",
    "few-shot",
    "zero-shot",
    "system prompt",
    "instruction tuning",
    "rag",
    "retrieval",
    "hallucination",
    "agent",
    "reasoning",
    "prompt injection",
    "evaluation",
    "alignment",
}


@dataclass
class GuardResult:
    allowed: bool
    reason: str


class DomainGuard:
    def evaluate(self, query: str) -> GuardResult:
        normalized = query.lower()
        if any(token in normalized for token in PROMPT_ENGINEERING_TERMS):
            return GuardResult(allowed=True, reason="in-domain")

        return GuardResult(
            allowed=False,
            reason=(
                "I can only answer questions about prompt engineering using the "
                "indexed knowledge base. Please ask a prompt-engineering question."
            ),
        )
