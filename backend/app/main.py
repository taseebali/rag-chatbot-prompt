from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.chat import router as chat_router
from app.api.ingest import router as ingest_router
from app.core.logging import configure_logging

# Configure logging on startup
configure_logging()

app = FastAPI(
    title="Prompt Engineering RAG",
    version="0.1.0",
    description="Domain-focused RAG chatbot for prompt engineering knowledge.",
)

app.include_router(chat_router, prefix="/chat", tags=["chat"])
app.include_router(ingest_router, prefix="/ingest", tags=["ingest"])


@app.get("/")
async def chat_ui() -> FileResponse:
    return FileResponse("app/ui/index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
