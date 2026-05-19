from app.models.schemas import ChatResponse


def has_citations(response: ChatResponse) -> float:
    return 1.0 if response.citations else 0.0


def grounded_score(response: ChatResponse) -> float:
    return 1.0 if response.grounded else 0.0


def abstention_score(response: ChatResponse, should_abstain: bool) -> float:
    return 1.0 if response.abstained == should_abstain else 0.0
