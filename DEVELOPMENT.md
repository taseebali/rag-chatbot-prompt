# Development Guide

This guide covers local development setup, code structure, and contribution workflows.

## Local Development Setup

### 1. Clone & Install

```bash
git clone <repository-url>
cd PromptRAG
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac

cd backend
pip install -r requirements.txt
```

### 2. Start Services (3 terminals)

**Terminal 1: Ollama**
```bash
ollama serve
```

**Terminal 2: Qdrant**
```bash
docker run -p 6333:6333 qdrant/qdrant
# Or locally: qdrant
```

**Terminal 3: FastAPI**
```bash
cd backend
uvicorn app.main:app --app-dir . --reload
```

Server runs on `http://localhost:8000`

---

## Code Structure

### Module Responsibilities

| Module | Purpose | Key Files |
|--------|---------|-----------|
| `api/` | HTTP endpoints | `chat.py`, `ingest.py` |
| `core/` | Configuration, logging | `config.py`, `logging.py` |
| `domain/` | Business rules | `guards.py` (domain filters) |
| `generation/` | Answer synthesis | `answerer.py` (LLM calls) |
| `ingestion/` | Document processing | `pipeline.py`, `loaders/` |
| `models/` | Data schemas | `schemas.py` (Pydantic models) |
| `retrieval/` | Vector search | `retriever.py`, `embeddings.py`, `indexer.py` |
| `services/` | Dependency injection | `runtime.py` (service container) |
| `ui/` | Frontend HTML | `index.html` (chat interface) |

---

## Dataflow

### Chat Request Flow

```
1. Client sends: POST /chat {"query": "..."}
   ↓
2. API validates input (schemas.py validators)
   ↓
3. DomainGuard.evaluate() → checks if prompt-engineering topic
   ↓
4. HybridRetriever.retrieve() → search vector DB for relevant chunks
   ↓
5. GroundedAnswerGenerator.generate() → calls Ollama to synthesize answer
   ↓
6. Return ChatResponse with answer + citations
```

### Ingestion Flow

```
1. Client sends: POST /ingest {"sources": [...]}
   ↓
2. API validates request
   ↓
3. IngestionPipeline loads documents:
   - PDF → pdf_loader.load_pdf()
   - Slides → slides_loader.load_slides()
   - Video/Audio → media_transcript_loader.load_media_transcript()
   ↓
4. chunker.chunk_document() → split into 1100-char chunks
   ↓
5. OllamaEmbeddingClient.embed() → convert chunks to vectors
   ↓
6. QdrantIndex.upsert_chunks() → persist to vector DB
   ↓
7. Return IngestResponse with statistics
```

---

## Adding New Features

### Add a New API Endpoint

1. **Define schema** in `models/schemas.py`:
```python
class MyRequest(BaseModel):
    param: str
    
    @field_validator("param")
    @classmethod
    def validate_param(cls, v: str) -> str:
        if not v:
            raise ValueError("param cannot be empty")
        return v

class MyResponse(BaseModel):
    result: str
```

2. **Create handler** in `api/new_endpoint.py`:
```python
from fastapi import APIRouter
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()

@router.post("", response_model=MyResponse)
async def my_endpoint(request: MyRequest):
    logger.info(f"Processing: {request.param}")
    return MyResponse(result="done")
```

3. **Register in main.py**:
```python
from app.api.new_endpoint import router as new_router
app.include_router(new_router, prefix="/my_endpoint", tags=["my_feature"])
```

### Add a New Document Loader

1. **Create loader** in `ingestion/loaders/my_format_loader.py`:
```python
from pathlib import Path
from app.core.logging import get_logger
from app.models.schemas import KnowledgeDocument, SourceType

logger = get_logger(__name__)

def load_my_format(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    try:
        # Your parsing logic here
        content = file_path.read_text()
        logger.info(f"Loaded {file_path.name}")
        return [
            KnowledgeDocument(
                doc_id=file_path.stem,
                source_type=SourceType.text,
                source_uri=str(file_path),
                title=title or file_path.stem,
                content=content,
                metadata={},
            )
        ]
    except Exception as exc:
        logger.error(f"Failed to load {file_path.name}: {exc}")
        raise
```

2. **Add source type** in `models/schemas.py`:
```python
class SourceType(str, Enum):
    # ... existing types ...
    my_format = "my_format"
```

3. **Register in pipeline** in `ingestion/pipeline.py`:
```python
def _load_source(self, path: str, source_type: SourceType, title: str | None) -> list[KnowledgeDocument]:
    if source_type == SourceType.pdf:
        return load_pdf(path, title=title)
    if source_type == SourceType.my_format:
        return load_my_format(path, title=title)
    # ... rest of method
```

### Modify Domain Guard

To allow other topics beside prompt engineering, edit `domain/guards.py`:

```python
PROMPT_ENGINEERING_TERMS = {
    "prompt",
    "chain-of-thought",
    # Add your terms here
}
```

Or replace with custom logic:
```python
class DomainGuard:
    def evaluate(self, query: str) -> GuardResult:
        if self.is_allowed_topic(query):
            return GuardResult(allowed=True, reason="in-domain")
        return GuardResult(allowed=False, reason="not in domain")
    
    def is_allowed_topic(self, query: str) -> bool:
        # Your custom logic
        ...
```

---

## Testing

### Run All Tests

```bash
pytest tests/ -v
```

### Run Specific Test

```bash
pytest tests/test_chat_grounding.py -v
```

### Write a New Test

Create `tests/test_my_feature.py`:

```python
from app.models.schemas import ChatRequest, ChatResponse

def test_my_feature():
    # Setup
    request = ChatRequest(query="test query")
    
    # Execute
    result = some_function(request)
    
    # Assert
    assert result is not None
```

**Run in isolation:**
```bash
pytest tests/test_my_feature.py::test_my_feature -v
```

---

## Debugging

### Enable Debug Logging

Set environment variable:
```bash
$env:RAG_APP_ENV = "dev"
```

Or in code:
```python
from app.core.logging import configure_logging
configure_logging("DEBUG")
```

### Add Breakpoints

Add to any code:
```python
import pdb; pdb.set_trace()  # Or use IDE debugger
```

### Inspect Vector DB

```python
from qdrant_client import QdrantClient

client = QdrantClient(url="http://localhost:6333")
collections = client.get_collections()
print(collections)
```

### Test Ollama Directly

```bash
curl -X POST http://localhost:11434/api/embeddings \
  -H "Content-Type: application/json" \
  -d '{"model":"nomic-embed-text","prompt":"test text"}'
```

---

## Common Development Tasks

### Update Dependencies

```bash
pip install -r requirements.txt --upgrade
pip freeze > requirements.txt
```

### Check Code Quality

```bash
# Install
pip install ruff pylint black

# Format
black backend/

# Lint
ruff check backend/
```

### Database Reset

```bash
# Delete all Qdrant collections
curl -X DELETE http://localhost:6333/collections/prompt_rag_knowledge
```

### Test with Sample Data

```bash
cp tests/sample.pdf data/pdfs/
python -m app.ingestion.bulk_index --input data/pdfs
```

---

## Configuration for Development

Create `.env` file:
```
RAG_OLLAMA_BASE_URL=http://localhost:11434
RAG_APP_ENV=dev
RAG_QDRANT_URL=http://localhost:6333
```

---

## Performance Profiling

Add timing to methods:
```python
import time
from app.core.logging import get_logger

logger = get_logger(__name__)

def slow_function():
    start = time.time()
    # ... code ...
    duration = time.time() - start
    logger.info(f"Operation took {duration:.2f}s")
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "ModuleNotFoundError" | Run `pip install -r requirements.txt` |
| Tests failing | Check services running (Ollama, Qdrant) |
| Slow embedding | Use smaller Ollama model or GPU |
| Empty results | Check documents were indexed: `bulk_index` |
| API timeout | Increase `RAG_OLLAMA_TIMEOUT_SECONDS` |

---

## Git Workflow

```bash
# Create feature branch
git checkout -b feature/my-feature

# Make changes + commit
git add backend/
git commit -m "Add my feature"

# Push & create PR
git push origin feature/my-feature
```

Use conventional commit messages:
- `feat:` New feature
- `fix:` Bug fix
- `refactor:` Code restructuring
- `docs:` Documentation
- `test:` Tests

Example: `git commit -m "feat: add custom domain terms"`
