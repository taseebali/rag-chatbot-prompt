# API Documentation

Complete reference for PromptRAG HTTP endpoints.

## Base URL

```
http://localhost:8000
```

## Authentication

Currently **no authentication** required. (Recommended for production: add API key auth)

---

## Endpoints

### 1. Health Check

Check if the server is running.

```http
GET /health
```

**Response** (200 OK):
```json
{
  "status": "ok"
}
```

**Example:**
```bash
curl http://localhost:8000/health
```

---

### 2. Chat

Submit a prompt engineering question and get a grounded answer with citations.

```http
POST /chat
Content-Type: application/json
```

**Request Body:**
```json
{
  "query": "What is few-shot prompting?",
  "top_k": 5
}
```

| Parameter | Type | Required | Range | Description |
|-----------|------|----------|-------|-------------|
| `query` | string | Yes | 1-5000 chars | The question to answer |
| `top_k` | integer | No | 1-20 | Number of documents to retrieve (default: 5) |

**Response** (200 OK):
```json
{
  "answer": "Few-shot prompting is a technique where you provide examples of the task you want the model to perform...",
  "citations": [
    {
      "doc_id": "paper-1::chunk-0",
      "source_uri": "data/pdfs/prompting_guide.pdf",
      "title": "The Prompting Engineering Guide",
      "locator": "page-5",
      "snippet": "Few-shot prompting uses a small number of examples to guide the model's behavior..."
    },
    {
      "doc_id": "paper-1::chunk-1",
      "source_uri": "data/pdfs/prompting_guide.pdf",
      "title": "The Prompting Engineering Guide",
      "locator": "page-6",
      "snippet": "Compared to zero-shot prompting, few-shot provides better performance on complex tasks..."
    }
  ],
  "grounded": true,
  "abstained": false
}
```

| Field | Type | Description |
|-------|------|-------------|
| `answer` | string | The generated answer |
| `citations` | array | List of source documents (max 4) |
| `grounded` | boolean | True if answer is based on retrieved documents |
| `abstained` | boolean | True if the model declined to answer (low confidence or out-of-domain) |

**Citation Object:**
| Field | Type | Description |
|-------|------|-------------|
| `doc_id` | string | Unique chunk identifier |
| `source_uri` | string | Path/URL to original document |
| `title` | string | Document title |
| `locator` | string | Page number, timestamp, or section (for traceability) |
| `snippet` | string | 220-char preview of the chunk |

**Error Responses:**

- **400 Bad Request** - Invalid input:
```json
{
  "detail": [
    {
      "type": "string_too_long",
      "loc": ["body", "query"],
      "msg": "String should have at most 5000 characters",
      "input": "..."
    }
  ]
}
```

- **422 Unprocessable Entity** - Validation failed:
```json
{
  "detail": [
    {
      "loc": ["body", "top_k"],
      "msg": "top_k must be between 1 and 20",
      "type": "value_error"
    }
  ]
}
```

- **500 Internal Server Error** - Server error:
```json
{
  "detail": "Internal server error: Ollama connection failed"
}
```

**Examples:**

```bash
# Simple query
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"What is chain-of-thought?"}'

# With custom retrieval count
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"Compare few-shot and zero-shot","top_k":10}'
```

**Python:**
```python
import httpx

client = httpx.Client(base_url="http://localhost:8000")
response = client.post(
    "/chat",
    json={"query": "Explain prompt injection attacks", "top_k": 5}
)
data = response.json()
print(data["answer"])
for citation in data["citations"]:
    print(f"  - {citation['title']} ({citation['locator']})")
```

**JavaScript:**
```javascript
const response = await fetch("http://localhost:8000/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ query: "What is RAG?", top_k: 5 })
});
const data = await response.json();
console.log(data.answer);
```

---

### 3. Ingest Documents

Upload and index documents to the knowledge base.

```http
POST /ingest
Content-Type: application/json
```

**Request Body:**
```json
{
  "sources": [
    {
      "path": "data/pdfs/paper.pdf",
      "source_type": "pdf",
      "title": "Optional Title",
      "metadata": {
        "author": "John Doe",
        "year": 2024
      }
    }
  ],
  "chunk_size": 1100,
  "chunk_overlap": 100
}
```

| Parameter | Type | Required | Range | Description |
|-----------|------|----------|-------|-------------|
| `sources` | array | Yes | 1+ items | List of documents to ingest |
| `chunk_size` | integer | No | 100-10000 | Characters per chunk (default: 1100) |
| `chunk_overlap` | integer | No | 0-1000 | Overlap between chunks (default: 100) |

**Source Object:**
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Yes | Relative or absolute file path |
| `source_type` | string | Yes | `pdf`, `slides`, `video`, `audio`, `text` |
| `title` | string | No | Custom document title (default: filename) |
| `metadata` | object | No | Custom key-value metadata |

**Response** (200 OK):
```json
{
  "ingested_sources": 1,
  "discovered_documents": 1,
  "parsed_documents": 1,
  "created_chunks": 42,
  "embedded_chunks": 42,
  "indexed_chunks": 42,
  "skipped_chunks": 0,
  "failed_chunks": 0,
  "warnings": []
}
```

| Field | Type | Description |
|-------|------|-------------|
| `ingested_sources` | integer | Total source files requested |
| `discovered_documents` | integer | Number of documents found in sources |
| `parsed_documents` | integer | Documents successfully parsed |
| `created_chunks` | integer | Total chunks created (before embedding) |
| `embedded_chunks` | integer | Chunks successfully embedded |
| `indexed_chunks` | integer | Chunks stored in vector DB |
| `skipped_chunks` | integer | Chunks not processed |
| `failed_chunks` | integer | Chunks that failed embedding |
| `warnings` | array | Non-fatal warnings (e.g., "Source not found") |

**Error Responses:**

- **400 Bad Request** - Invalid input:
```json
{
  "detail": [
    {
      "loc": ["body", "sources"],
      "msg": "sources list cannot be empty",
      "type": "value_error"
    }
  ]
}
```

- **422 Unprocessable Entity** - Validation failed:
```json
{
  "detail": [
    {
      "loc": ["body", "chunk_size"],
      "msg": "chunk_size must be between 100 and 10000",
      "type": "value_error"
    }
  ]
}
```

- **500 Internal Server Error** - Server error:
```json
{
  "detail": "Ingestion error: Vector database connection failed"
}
```

**Examples:**

```bash
# Ingest a single PDF
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "sources": [
      {
        "path": "data/pdfs/guide.pdf",
        "source_type": "pdf",
        "title": "Prompting Guide"
      }
    ]
  }'

# Ingest multiple files with custom chunking
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "sources": [
      {"path": "data/pdfs/paper1.pdf", "source_type": "pdf"},
      {"path": "data/pdfs/paper2.pdf", "source_type": "pdf"},
      {"path": "data/slides/deck.pptx", "source_type": "slides"}
    ],
    "chunk_size": 1500,
    "chunk_overlap": 200
  }'
```

**Python:**
```python
import httpx

client = httpx.Client(base_url="http://localhost:8000")
response = client.post(
    "/ingest",
    json={
        "sources": [
            {
                "path": "data/pdfs/paper.pdf",
                "source_type": "pdf",
                "title": "My Paper"
            }
        ],
        "chunk_size": 1100,
        "chunk_overlap": 100
    }
)
result = response.json()
print(f"Indexed {result['indexed_chunks']} chunks")
if result['warnings']:
    for warning in result['warnings']:
        print(f"  Warning: {warning}")
```

**JavaScript:**
```javascript
const response = await fetch("http://localhost:8000/ingest", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    sources: [
      {
        path: "data/pdfs/guide.pdf",
        source_type: "pdf"
      }
    ]
  })
});
const result = await response.json();
console.log(`Indexed ${result.indexed_chunks} chunks`);
```

---

## Validation Rules

### Chat Request

| Field | Rules |
|-------|-------|
| `query` | Required, non-empty, max 5000 characters |
| `top_k` | Optional (default: 5), must be 1-20 |

### Ingest Request

| Field | Rules |
|-------|-------|
| `sources` | Required, non-empty list |
| `sources[].path` | Required, non-empty string |
| `sources[].source_type` | Required, must be: pdf, slides, video, audio, text |
| `chunk_size` | Optional, must be 100-10000 |
| `chunk_overlap` | Optional, must be 0-1000 |

---

## Response Codes

| Code | Meaning | Possible Causes |
|------|---------|-----------------|
| 200 | Success | Request processed successfully |
| 400 | Bad Request | Invalid parameter format |
| 422 | Validation Error | Parameter out of range or wrong type |
| 500 | Server Error | LLM unavailable, DB error, internal bug |

---

## Rate Limiting (Future)

Currently no rate limiting. Production deployment may add:
- Per-IP request throttling
- Token-based quota system

---

## Monitoring & Observability

All requests/responses are logged with:
- Timestamp
- Request type & parameters
- Response status
- Duration (estimated)
- Errors & warnings

To view logs:
```bash
# See logs in console
# Check logs via: tail -f app.log (if configured)
```

---

## Webhooks (Not Implemented)

Future enhancement: Async ingestion with webhooks for large jobs.

---

## SDK Examples

### Python (httpx)

```python
import httpx
import json

class PromptRAGClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.client = httpx.Client(base_url=base_url)
    
    def chat(self, query: str, top_k: int = 5):
        """Ask a question."""
        response = self.client.post(
            "/chat",
            json={"query": query, "top_k": top_k}
        )
        response.raise_for_status()
        return response.json()
    
    def ingest(self, sources: list, chunk_size=1100):
        """Ingest documents."""
        response = self.client.post(
            "/ingest",
            json={
                "sources": sources,
                "chunk_size": chunk_size
            }
        )
        response.raise_for_status()
        return response.json()

# Usage
client = PromptRAGClient()
result = client.chat("What is prompt engineering?")
print(result["answer"])
```

### JavaScript (fetch)

```javascript
class PromptRAGClient {
  constructor(baseUrl = "http://localhost:8000") {
    this.baseUrl = baseUrl;
  }

  async chat(query, topK = 5) {
    const response = await fetch(`${this.baseUrl}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK })
    });
    return response.json();
  }

  async ingest(sources, chunkSize = 1100) {
    const response = await fetch(`${this.baseUrl}/ingest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sources, chunk_size: chunkSize })
    });
    return response.json();
  }
}

// Usage
const client = new PromptRAGClient();
const result = await client.chat("Explain few-shot prompting");
console.log(result.answer);
```

---

## OpenAPI / Swagger

Swagger UI available at:
```
http://localhost:8000/docs
```

ReDoc available at:
```
http://localhost:8000/redoc
```

(Automatically generated from FastAPI)
