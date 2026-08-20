from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.chat import router as chat_router
from app.api.ingest import router as ingest_router

UI_DIR = Path(__file__).resolve().parent / "ui"

app = FastAPI(
    title="Prompt Engineering RAG",
    version="1.0.0",
    description=(
        "RAG assistant for prompt-engineering questions. "
        "Ingests PDFs, slides, videos, images, and web pages (files or live URLs). "
        "Supports cosine and Euclidean distance retrieval comparison."
    ),
)

app.include_router(chat_router, prefix="/chat", tags=["chat"])
app.include_router(ingest_router, prefix="/ingest", tags=["ingest"])


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse(UI_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
