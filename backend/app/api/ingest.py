from fastapi import APIRouter, Depends, HTTPException

from app.core.logging import get_logger
from app.models.schemas import IngestRequest, IngestResponse
from app.services.runtime import get_runtime

logger = get_logger(__name__)

router = APIRouter()


@router.post("", response_model=IngestResponse)
async def ingest(
    request: IngestRequest,
    runtime=Depends(get_runtime),
) -> IngestResponse:
    try:
        pipeline = runtime.ingestion_pipeline
        result = pipeline.ingest(request)
        logger.info(f"Ingest completed: sources={result.ingested_sources}, chunks={result.created_chunks}, indexed={result.indexed_chunks}")
        return result
    except Exception as exc:
        logger.error(f"Ingest request failed: {exc}")
        raise HTTPException(status_code=500, detail=f"Ingestion error: {str(exc)}")
