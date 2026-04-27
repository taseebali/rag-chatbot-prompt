from fastapi import APIRouter, Depends

from app.models.schemas import IngestRequest, IngestResponse
from app.services.runtime import get_runtime

router = APIRouter()


@router.post("", response_model=IngestResponse)
async def ingest(
    request: IngestRequest,
    runtime=Depends(get_runtime),
) -> IngestResponse:
    pipeline = runtime.ingestion_pipeline
    result = pipeline.ingest(request)
    return result
