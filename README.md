# PromptRAG - Domain-Focused RAG Chatbot

A locally-hosted prompt engineering knowledge assistant powered by **Ollama** and **Qdrant**, designed to provide grounded, cited answers from your document corpus.

## Features

- 🌐 **Local-first**: All processing happens on your machine (Ollama, vector DB, no cloud required)
- 📚 **Multi-format Ingestion**: PDFs, PowerPoint slides, transcripts (audio/video), plain text
- 🔄 **Hybrid Retrieval**: Vector similarity search from embeddings
- 🎯 **Domain-Focused**: Restrict answers to specific topics (prompt engineering by default)
- 📝 **Grounded Answers**: All responses include citations to source documents
- 🛡️ **Abstention**: Declines to answer when confidence is low
- ⚡ **Input Validation**: Prevents malformed requests and abuse

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Server                       │
│  (Validation, Routing, Error Handling)                  │
└────────────┬─────────────────────────────────┬──────────┘
             │                                 │
      ┌──────▼────────┐            ┌──────────▼─────┐
      │  Chat Engine  │            │ Ingestion      │
      │  - Guard      │            │ Pipeline       │
      │  - Retriever  │            │                │
      │  - Answerer   │            └──────┬─────────┘
      └──────┬────────┘                   │
             │                   ┌────────▼─────────┐
             │                   │ Loaders:         │
             │                   │ - PDF            │
             │                   │ - Slides         │
             │                   │ - Transcripts    │
             │                   │ - Text           │
             │                   └────────┬─────────┘
             │                           │
      ┌──────▼──────────────────────────▼──────┐
      │   Embedding Client (Ollama)            │
      │   - Text → Vector                      │
      └──────┬───────────────────────────────┬─┘
             │                               │
      ┌──────▼─────────────┐      ┌──────────▼─────────┐
      │  Qdrant Vector DB  │      │ LLM (Ollama)       │
      │  (Persistence)     │      │ (Answer Generation)│
      └────────────────────┘      └────────────────────┘
```

## Quick Start

### 1. Prerequisites

- Python 3.10+
- Ollama (installed locally)
- Docker (for Qdrant, optional - can run locally)

### 2. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Start Services

**Terminal 1: Ollama**
```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
ollama serve  # keeps running
```

**Terminal 2: Qdrant** (via Docker)
```bash
docker run -p 6333:6333 qdrant/qdrant
```

Or download Qdrant and run locally.

### 4. Index Your Documents

Place your documents in `data/`:
```
data/
├── pdfs/
│   ├── paper1.pdf
│   └── paper2.pdf
└── videos/
    └── lecture.mp4.txt  # (transcript alongside media)
```

For images, include a matching `.txt` sidecar (e.g., `diagram.png` + `diagram.txt`) or
install OCR dependencies (`pillow`, `pytesseract`) with Tesseract available on PATH.

Then index:
```bash
cd backend
python -m app.ingestion.bulk_index --input data/pdfs
```

### 5. Run the Server

```bash
cd backend
uvicorn app.main:app --app-dir . --reload
```

Visit `http://localhost:8000` to use the chat UI.

---

## Configuration

Set environment variables to customize behavior:

```bash
# LLM
RAG_OLLAMA_BASE_URL=http://localhost:11434
RAG_OLLAMA_MODEL=llama3.1:8b
RAG_EMBEDDING_MODEL=nomic-embed-text
RAG_OLLAMA_TIMEOUT_SECONDS=45

# Vector Database
RAG_QDRANT_URL=http://localhost:6333
RAG_QDRANT_COLLECTION=prompt_rag_knowledge
RAG_QDRANT_API_KEY=optional_key
RAG_QDRANT_DISTANCE=euclid

# Ingestion
RAG_CHUNK_SIZE=1100
RAG_CHUNK_OVERLAP=100
RAG_INDEX_BATCH_SIZE=64

# Retrieval
RAG_MIN_RETRIEVAL_SCORE=0.12
RAG_TOP_K_DEFAULT=5

# App
RAG_APP_ENV=dev
RAG_DATA_ROOT=data
```

---

## API Reference

### Health Check
```http
GET /health
```
Returns `{"status": "ok"}`

### Chat
```http
POST /chat
Content-Type: application/json

{
  "query": "What is chain-of-thought prompting?",
  "top_k": 5
}
```

**Response:**
```json
{
  "answer": "Chain-of-thought (CoT) is a prompting technique that...",
  "citations": [
    {
      "doc_id": "paper-1::chunk-0",
      "source_uri": "data/pdfs/paper.pdf",
      "title": "Paper Title",
      "locator": "page-3",
      "snippet": "Chain-of-thought prompting improves reasoning..."
    }
  ],
  "grounded": true,
  "abstained": false
}
```

**Validation Rules:**
- `query`: Required, 1-5000 characters
- `top_k`: Optional (default: 5), range: 1-20

**Error Responses:**
- `400`: Validation error (invalid input)
- `500`: Server error (LLM/database unavailable)

### Ingest Documents
```http
POST /ingest
Content-Type: application/json

{
  "sources": [
    {
      "path": "data/pdfs/file.pdf",
      "source_type": "pdf",
      "title": "Optional Custom Title",
      "metadata": {"custom_field": "value"}
    }
  ],
  "chunk_size": 1100,
  "chunk_overlap": 100
}
```

**Response:**
```json
{
  "ingested_sources": 1,
  "discovered_documents": 1,
  "parsed_documents": 1,
  "created_chunks": 45,
  "embedded_chunks": 45,
  "indexed_chunks": 45,
  "skipped_chunks": 0,
  "failed_chunks": 0,
  "warnings": []
}
```

**Validation Rules:**
- `sources`: Required, non-empty list
- `chunk_size`: Optional, range: 100-10000
- `chunk_overlap`: Optional, range: 0-1000

---

## Project Structure

```
backend/app/
├── api/                  # FastAPI routes
│   ├── chat.py          # Chat endpoint
│   └── ingest.py        # Ingestion endpoint
├── core/                # Core configuration
│   ├── config.py        # Settings & env vars
│   └── logging.py       # Structured logging
├── domain/              # Business logic
│   └── guards.py        # Domain guards (restrict to prompt eng)
├── generation/          # Answer synthesis
│   └── answerer.py      # LLM-based answer generation
├── ingestion/           # Document processing
│   ├── pipeline.py      # Main ingestion pipeline
│   ├── chunker.py       # Text chunking
│   ├── bulk_index.py    # CLI for bulk indexing
│   └── loaders/         # Format-specific loaders
│       ├── pdf_loader.py
│       ├── slides_loader.py
│       └── media_transcript_loader.py
├── models/              # Pydantic schemas
│   └── schemas.py       # Request/response models
├── retrieval/           # Vector search
│   ├── embeddings.py    # Ollama embedding client
│   ├── indexer.py       # Qdrant vector store
│   └── retriever.py     # Hybrid search
├── services/            # Services & DI
│   └── runtime.py       # Runtime container
├── ui/                  # Frontend
│   └── index.html       # Chat UI
└── main.py              # FastAPI app setup
```

---

## Logging

The application uses Python's standard `logging` module. Logs are output to stdout with format:

```
2026-04-27 14:23:45 - app.generation.answerer - WARNING - Ollama generation failed, falling back to composed answer: ...
```

Configure log level via:
```python
from app.core.logging import configure_logging
configure_logging(level="DEBUG")  # or INFO, WARNING, ERROR
```

---

## Error Handling

### Common Issues

**"Connection refused on localhost:11434"**
- Ollama is not running. Start it with `ollama serve`

**"Collection not found"**
- Vector DB is empty. Run `python -m app.ingestion.bulk_index --input data/pdfs`

**"Empty embedding vector"**
- Embedding model failed. Check Ollama logs and try embedding a longer text

**Validation errors in response**
- Check request format against API reference above
- Ensure `query` is not empty and under 5000 characters

### Debug Mode

```bash
# Run with DEBUG logging
RAG_APP_ENV=dev python -m app.core.logging
# Or set in code:
from app.core.logging import configure_logging
configure_logging("DEBUG")
```

---

## Testing

Run tests with pytest:

```bash
cd backend
pytest tests/ -v
```

Tests include:
- **test_domain_guard.py** - Domain restriction logic
- **test_chat_grounding.py** - Answer generation and abstention
- **test_ingestion_pipeline.py** - Document chunking and embedding
- **test_retriever.py** - Vector search retrieval

---

## Performance Tips

1. **Larger Chunk Size**: If you have long documents, increase `RAG_CHUNK_SIZE` (1100-2000) for fewer chunks
2. **Batch Indexing**: Use `RAG_INDEX_BATCH_SIZE` to tune embedding performance (64-256 recommended)
3. **Faster Model**: Use a smaller Ollama model (e.g., `mistral:7b` is faster than `llama3.1:8b`)
4. **GPU Acceleration**: Enable GPU in Ollama if available

---

## Production Considerations

- **Auth**: Add API key authentication (not implemented)
- **CORS**: Configure CORS for frontend origin if serving from different domain
- **Error Logging**: Wire logging to centralized logging system
- **Rate Limiting**: Add request throttling (not implemented)
- **Caching**: Consider caching common embeddings
- **Monitoring**: Add metrics for retrieval quality, latency, etc.

---

## License

MIT (update as needed)

---

## Support

For issues or questions:
1. Check logs with `RAG_APP_ENV=dev`
2. Verify services are running (Ollama + Qdrant)
3. Test with sample documents first
