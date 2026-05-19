from fastapi import APIRouter, Depends

from app.domain.guards import DomainGuard
from app.generation.answerer import GroundedAnswerGenerator
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    CompareResponse,
    RetrievalHit,
)
from app.retrieval.retriever import DualMethodRetriever, ScoredChunk
from app.services.runtime import get_runtime

router = APIRouter()


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    runtime=Depends(get_runtime),
) -> ChatResponse:
    guard: DomainGuard = runtime.guard
    retriever: DualMethodRetriever = runtime.retriever
    answerer: GroundedAnswerGenerator = runtime.answerer

    guard_result = guard.evaluate(request.query)
    if not guard_result.allowed:
        return ChatResponse(
            answer=guard_result.reason,
            citations=[],
            grounded=False,
            abstained=True,
            retrieval_method=request.method,
        )

    retrieval_result = retriever.retrieve(
        request.query,
        top_k=request.top_k,
        method=request.method,
    )
    response = answerer.generate(
        query=request.query,
        retrieved_chunks=retrieval_result.chunks,
        retrieval_score=retrieval_result.score,
    )
    response.retrieval_method = retrieval_result.method
    return response


@router.post("/compare", response_model=CompareResponse)
async def compare_retrieval(
    request: CompareRequest,
    runtime=Depends(get_runtime),
) -> CompareResponse:
    guard: DomainGuard = runtime.guard
    retriever: DualMethodRetriever = runtime.retriever

    guard_result = guard.evaluate(request.query)
    if not guard_result.allowed:
        return CompareResponse(
            query=request.query,
            cosine=[],
            euclidean=[],
            overlap_doc_ids=[],
            note=guard_result.reason,
        )

    retriever.vector_store.invalidate()
    comparison = retriever.compare_methods(request.query, top_k=request.top_k)
    cosine_hits = [_to_schema_hit(hit) for hit in comparison.cosine]
    euclidean_hits = [_to_schema_hit(hit) for hit in comparison.euclidean]
    cosine_ids = {hit.doc_id for hit in cosine_hits}
    euclidean_ids = {hit.doc_id for hit in euclidean_hits}

    return CompareResponse(
        query=request.query,
        cosine=cosine_hits,
        euclidean=euclidean_hits,
        overlap_doc_ids=sorted(cosine_ids & euclidean_ids),
        note=(
            "Cosine ranks by angle (higher raw score = more similar). "
            "Euclidean ranks by straight-line distance (lower raw distance = more similar). "
            "Rankings often differ when vector lengths vary."
        ),
    )


def _to_schema_hit(hit: ScoredChunk) -> RetrievalHit:
    doc = hit.document
    return RetrievalHit(
        doc_id=doc.doc_id,
        title=doc.title,
        source_uri=doc.source_uri,
        locator=doc.timestamp_or_page or doc.section,
        snippet=doc.content[:220].strip(),
        score=hit.score,
        raw_score=hit.raw_score,
        method=hit.method,
    )
