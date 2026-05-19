# PromptRAG Backend

## Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend --reload
```

Run Ollama locally (example):

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
ollama run llama3.1:8b
```

Run Qdrant locally (example with Docker):

```bash
docker run -p 6333:6333 qdrant/qdrant
```

Bulk index your corpus once (or whenever files change):

```bash
python -m app.ingestion.bulk_index --input data/pdfs
```

Optional env vars:

- `RAG_OLLAMA_BASE_URL` (default `http://localhost:11434`)
- `RAG_OLLAMA_MODEL` (default `llama3.1:8b`)
- `RAG_EMBEDDING_MODEL` (default `nomic-embed-text`)
- `RAG_QDRANT_URL` (default `http://localhost:6333`)
- `RAG_QDRANT_COLLECTION` (default `prompt_rag_knowledge`)
- `RAG_QDRANT_DISTANCE` (default `euclid`)

## API

- `GET /health`
- `GET /` (UI chat client)
- `POST /ingest`
- `POST /chat`

## Notes

- This assistant is restricted to prompt-engineering queries.
- Responses are grounded in retrieved chunks and include citations.
- Final answer synthesis is generated via local Ollama.
- Retrieval vectors are persisted in Qdrant across app restarts.
- Image ingestion supports sidecar `.txt` files or OCR when `pillow` + `pytesseract` are available.
