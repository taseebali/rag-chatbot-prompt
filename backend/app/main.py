from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.chat import router as chat_router
from app.api.ingest import router as ingest_router


app = FastAPI(
    title="Prompt Engineering RAG",
    version="1.0.0",
    description=(
        "RAG assistant for prompt-engineering questions. "
        "Supports cosine similarity and Euclidean distance retrieval comparison."
    ),
)

app.include_router(chat_router, prefix="/chat", tags=["chat"])
app.include_router(ingest_router, prefix="/ingest", tags=["ingest"])


@app.get("/")
async def chat_ui() -> FileResponse:
    return FileResponse("backend/app/ui/index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
