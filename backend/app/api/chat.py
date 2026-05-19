from fastapi import APIRouter, Depends, HTTPException

from app.core.logging import get_logger
from app.domain.guards import DomainGuard
from app.generation.answerer import GroundedAnswerGenerator
from app.models.schemas import ChatRequest, ChatResponse
from app.retrieval.retriever import HybridRetriever
from app.services.runtime import get_runtime

logger = get_logger(__name__)

router = APIRouter()


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    runtime=Depends(get_runtime),
) -> ChatResponse:
    try:
        guard: DomainGuard = runtime.guard
        retriever: HybridRetriever = runtime.retriever
        answerer: GroundedAnswerGenerator = runtime.answerer

        guard_result = guard.evaluate(request.query)
        if not guard_result.allowed:
            return ChatResponse(
                answer=guard_result.reason,
                citations=[],
                grounded=False,
                abstained=True,
            )

        retrieval_result = retriever.retrieve(request.query, top_k=request.top_k)
        return answerer.generate(
            query=request.query,
            retrieved_chunks=retrieval_result.chunks,
            retrieval_score=retrieval_result.score,
        )
    except Exception as exc:
        logger.error(f"Chat request failed: {exc}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(exc)}")
