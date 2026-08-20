from fastapi import APIRouter, Depends

from app.models.schemas import IngestRequest, IngestResponse, IngestSource, SourceType
from app.services.runtime import get_runtime

router = APIRouter()


@router.post("", response_model=IngestResponse)
async def ingest(request: IngestRequest, runtime=Depends(get_runtime)) -> IngestResponse:
    return runtime.ingestion_pipeline.ingest(request)


@router.post("/url", response_model=IngestResponse)
async def ingest_url(
    url: str,
    title: str | None = None,
    runtime=Depends(get_runtime),
) -> IngestResponse:
    """Scrape a live web page by URL and add it to the knowledge base."""
    request = IngestRequest(
        sources=[IngestSource(path=url, source_type=SourceType.web, title=title)]
    )
    return runtime.ingestion_pipeline.ingest(request)
