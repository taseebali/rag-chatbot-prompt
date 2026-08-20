# PromptRAG Backend Guide

## What This Project Is

This backend is a small multimodal Retrieval-Augmented Generation (RAG) service focused on prompt-engineering questions.

It does four main things:

1. Ingests source material into a knowledge base.
2. Chunks the extracted text.
3. Embeds those chunks with Ollama and stores them in Qdrant.
4. Answers prompt-engineering questions by retrieving relevant chunks and grounding the answer in those chunks.

The backend also exposes a comparison mode so you can compare cosine similarity vs Euclidean distance over the same indexed data.

## How To Run It

### Runtime dependencies

This folder does not include a `pyproject.toml` or `requirements.txt`, so the install list has to be inferred from imports.

Required Python packages:

- `fastapi`
- `uvicorn`
- `pydantic`
- `pydantic-settings`
- `qdrant-client`
- `httpx`
- `numpy`
- `pypdf`
- `python-pptx`
- `beautifulsoup4`
- `pillow`

Optional Python packages:

- `faster-whisper` for audio/video transcription

External services/tools:

- Qdrant on `http://localhost:6333`
- Ollama on `http://localhost:11434`
- Ollama models:
  - `llama3.1:8b` for answer generation
  - `nomic-embed-text` for embeddings
  - `llava` for image description
- `ffmpeg` if you want Whisper transcription for video/audio

### Suggested local setup

From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn pydantic pydantic-settings qdrant-client httpx numpy pypdf python-pptx beautifulsoup4 pillow
python -m pip install faster-whisper
```

Start Qdrant and Ollama separately, then pull the models in Ollama:

```powershell
ollama pull llama3.1:8b
ollama pull nomic-embed-text
ollama pull llava
```

### Index content

The README is stale here. The current bulk indexing entrypoint is:

```powershell
python -m app.ingestion.pipeline
```

You can either rely on the default folders or pass your own:

```powershell
python -m app.ingestion.pipeline --input data/pdfs data/html data/images data/videos
```

Default folders come from `RAG_DATA_DIRS` and currently resolve to:

- `data/pdfs`
- `data/video`
- `data/videos`
- `data/images`
- `data/html`

### Start the API

From `backend/`:

```powershell
uvicorn app.main:app --reload
```

Then open:

- `http://127.0.0.1:8000/` for the UI
- `http://127.0.0.1:8000/health` for the health check

## Direct Answers To The Common Questions

### 1. How can I run it?

At a high level:

1. Install the Python dependencies.
2. Start Qdrant.
3. Start Ollama and pull `llama3.1:8b`, `nomic-embed-text`, and optionally `llava`.
4. Put source files into the data folders or call the ingest API.
5. Run `python -m app.ingestion.pipeline` to index local content.
6. Start the API with `uvicorn app.main:app --reload`.

### 2. What do I have to chunk before running the program, if something is new?

You do not manually chunk new content. The backend chunks automatically during ingestion.

What you do need to provide:

- New PDFs, slides, text files, HTML files, images, audio, or video in the configured folders, or
- A live URL through `POST /ingest/url`

Chunking behavior:

- Implemented in `app/ingestion/chunker.py`
- Character-based chunking
- Default `chunk_size = 1100`
- Default `chunk_overlap = 100`

Special case for audio/video:

- If `RAG_ENABLE_VIDEO_TRANSCRIPTION=true` or the default remains enabled, the system will try to create a transcript automatically with Whisper.
- If transcription is disabled, a sidecar `.txt` transcript must already exist beside the media file.

### 3. Web scraping is working or not?

Live URL scraping is implemented end-to-end, but not fully proven in this environment.

What is implemented:

- UI form for URL ingestion in `app/ui/index.html`
- API route `POST /ingest/url` in `app/api/ingest.py`
- Live fetch via `httpx` in `app/ingestion/loaders.py`
- HTML extraction via BeautifulSoup with a regex fallback
- Indexed result flows into the same chunk/embed/store pipeline as local files

What limits confidence:

- There is no dedicated automated test for URL scraping.
- I could not run the test suite here because `pytest` is not installed in the environment.
- Scraping is simple HTTP fetch + HTML parsing only. It will not render JavaScript-heavy pages.
- It also depends on network reachability and the target site allowing fetches.

Practical conclusion:

- For normal static or mostly server-rendered pages, it should work.
- For JS-rendered sites, login-protected pages, or sites blocking bots, expect failures or partial extraction.

### 4. If I want to remove web scraping, how?

There are two clean options.

#### Option A: Remove only live URL scraping, keep local HTML file ingestion

This is the safer option.

Change:

- Delete or disable `POST /ingest/url` in `app/api/ingest.py`
- Remove the URL ingestion UI block and its JavaScript from `app/ui/index.html`
- Change `load_html()` in `app/ingestion/loaders.py` so it rejects `http://` and `https://` inputs instead of calling `_scrape_url()`
- Update `app/main.py` description text to stop claiming support for live URLs

This keeps:

- Local `.html` and `.htm` file ingestion
- The rest of the RAG pipeline unchanged

#### Option B: Remove all web source support

This is broader.

Change:

- Remove `SourceType.web` from `app/models/schemas.py`
- Remove `.html` and `.htm` from `SUPPORTED_SUFFIXES` in `app/ingestion/pipeline.py`
- Remove `load_html()` support from `app/ingestion/pipeline.py`
- Remove `POST /ingest/url` from `app/api/ingest.py`
- Remove the web ingestion UI from `app/ui/index.html`
- Update `app/main.py` description

This removes both:

- Live URL scraping
- Local HTML page ingestion

## Code Structure

### Entrypoint and API

- `app/main.py`: creates the FastAPI app, mounts the chat and ingest routers, serves the static HTML UI, exposes `/health`
- `app/api/chat.py`: main question-answering endpoint and retrieval comparison endpoint
- `app/api/ingest.py`: ingestion endpoint for structured ingest requests and a convenience URL-ingest endpoint

### Runtime Wiring

- `app/services/runtime.py`: builds the singleton runtime container
- Creates:
  - Qdrant client
  - embedding client
  - vector cache
  - retriever
  - answer generator
  - ingestion pipeline

This is the central dependency assembly point.

### Configuration

- `app/core/config.py`

Configuration uses `pydantic-settings` with the `RAG_` prefix.

Important settings:

- `RAG_OLLAMA_BASE_URL`
- `RAG_OLLAMA_MODEL`
- `RAG_EMBEDDING_MODEL`
- `RAG_QDRANT_URL`
- `RAG_QDRANT_COLLECTION`
- `RAG_CHUNK_SIZE`
- `RAG_CHUNK_OVERLAP`
- `RAG_DATA_DIRS`
- `RAG_ENABLE_VIDEO_TRANSCRIPTION`

Why this design:

- Simple local development
- Environment-driven overrides without hardcoding
- No separate config file format required

## Ingestion Workflow

### Step 1: Discover sources

Bulk indexing lives in `app/ingestion/pipeline.py`.

It scans configured folders recursively and only considers supported extensions:

- PDF
- PPTX
- audio/video
- text
- image
- HTML

It also keeps an incremental manifest at `data/.index_manifest.json` so unchanged files are skipped.

Why this design:

- Faster re-indexing
- Simple file-based state
- Good enough for a local or prototype knowledge base

### Step 2: Load each source into `KnowledgeDocument`

Implemented in `app/ingestion/loaders.py`.

Per-type behavior:

- PDF: one document per page when extraction succeeds
- PPTX: one document per slide when extraction succeeds
- audio/video: transcript-based segments, preferably timestamped
- image: described by `llava`, with Pillow metadata fallback
- HTML/local web file: parsed into cleaned text
- live URL: fetched with `httpx`, then parsed as HTML
- plain text: raw file contents

Why this design:

- Normalizes many file types into one internal schema
- Makes retrieval logic source-agnostic
- Preserves page, slide, and timestamp locators for citations

### Step 3: Chunk

Implemented in `app/ingestion/chunker.py`.

Chunking is:

- Character-based
- Sliding window
- Overlap-aware

Each chunk copies the original document and adds metadata:

- `chunk_index`
- `char_start`
- `char_end`

Why this design:

- Easy to explain
- Fast to implement
- Works across many source types without tokenizer dependencies

Tradeoff:

- Character chunking is simple, but not semantically aware
- It may cut sentences or sections awkwardly

### Step 4: Embed and upsert

Embedding is done in `app/retrieval/embeddings.py`.

Storage is handled by `app/retrieval/indexer.py`.

Flow:

1. Each chunk is embedded with Ollama.
2. The first successful embedding determines Qdrant vector size.
3. Chunks are upserted into Qdrant using a stable UUID derived from `source_uri` and `doc_id`.

Why this design:

- Ollama keeps inference local
- Qdrant is purpose-built for vector storage
- Stable IDs make re-indexing deterministic

## Retrieval Workflow

### Dual retrieval modes

Implemented in `app/retrieval/retriever.py`.

Two similarity strategies are supported:

- Cosine similarity
- Euclidean distance

Normal answer generation uses cosine by default.

The compare endpoint can show both methods side by side.

Why this design:

- Cosine is standard for text embeddings
- Euclidean is included for teaching, comparison, and experimentation

### In-memory cache plus Qdrant fallback

Implemented in `app/retrieval/vector_store.py`.

Behavior:

- On retrieval, the backend tries to load all vectors from Qdrant into memory.
- If successful, comparisons can be done locally with NumPy.
- If not, standard Qdrant search is used as a fallback.

Why this design:

- Enables dual-method ranking without asking Qdrant for custom ranking logic
- Keeps comparison behavior simple and transparent

Tradeoff:

- Loading all vectors into memory will not scale well to large collections

## Generation Workflow

Implemented in `app/generation/answerer.py`.

Flow:

1. If no useful chunks are retrieved, the system abstains.
2. If enough evidence exists, citations are built from the retrieved chunks.
3. Ollama is prompted to answer using only the provided evidence.
4. A formatted source footer is appended.
5. If Ollama fails, a fallback answer is composed directly from chunk snippets.

Why this design:

- Encourages grounded answers
- Makes evidence visible to the user
- Provides graceful degradation when the generation call fails

## Domain Restriction

Implemented in `app/domain/guards.py`.

The backend only answers prompt-engineering-related questions.

It checks the query for prompt-engineering terms such as:

- `prompt`
- `few-shot`
- `rag`
- `prompt injection`
- `alignment`

Why this design:

- Keeps the assistant within the intended domain
- Reduces off-topic answers
- Simplifies evaluation

Tradeoff:

- It is keyword-based and brittle
- Legitimate in-domain questions can be rejected if they do not match the hardcoded vocabulary

## UI Workflow

Implemented in `app/ui/index.html`.

The UI is a single static HTML page served directly by FastAPI.

It supports:

- asking a chat question
- comparing cosine vs Euclidean retrieval
- indexing a live URL

Why this design:

- Minimal moving parts
- No separate frontend build system
- Easy demo and local development workflow

Tradeoff:

- The UI is tightly coupled to the backend routes
- There is no component structure or frontend test layer

## Tech Stack And Why

### FastAPI

Used for the HTTP API and static UI serving.

Why:

- Lightweight
- Simple request/response modeling
- Good fit for small backend services

### Pydantic / pydantic-settings

Used for API schemas and environment configuration.

Why:

- Strong typed request/response contracts
- Easy environment variable mapping

### Ollama

Used for:

- embeddings
- answer generation
- image description

Why:

- Keeps the system local-first
- Easy local model switching
- Good fit for a prototype RAG stack

### Qdrant

Used as the vector database.

Why:

- Straightforward Python client
- Good vector search primitives
- Clean local development story

### NumPy

Used for in-memory similarity calculations.

Why:

- Simple and fast for matrix math
- Needed for the dual-method comparison feature

### httpx

Used for:

- Ollama API calls
- live URL fetching

Why:

- Consistent HTTP client for local services and scraping

### pypdf / python-pptx / Pillow / BeautifulSoup / faster-whisper

Used for multimodal ingestion.

Why:

- Each library covers one source type well enough for a practical prototype
- The project favors simple adapters over a larger document-processing framework

## Tests And Verification Status

There are tests in `tests/` for:

- domain guard behavior
- retriever behavior
- ingestion pipeline flow
- answer grounding behavior

Important limitation:

- I could not execute the tests in this environment because `pytest` is not installed.

Important gap:

- There is no automated test specifically covering live web scraping.

## Important Notes And Risks

### 1. README command drift

The README still references:

```text
python -m app.ingestion.bulk_index
```

But the current code has the bulk index CLI inside:

```text
python -m app.ingestion.pipeline
```

### 2. Dependency manifest is missing

There is no local dependency file in this folder, which makes setup reproducibility weaker.

### 3. Web scraping is basic

It fetches raw HTML only. It is not a browser scraper.

### 4. In-memory vector loading may become a bottleneck

The compare mode loads vectors into memory for local NumPy ranking.

### 5. Domain guard is heuristic

It is intentionally simple, but that simplicity also means false negatives are possible.

## If You Want To Improve It Next

High-value improvements:

1. Add a real `pyproject.toml` or `requirements.txt`.
2. Fix the stale README command.
3. Add tests for `POST /ingest/url` and `load_html()` URL scraping.
4. Make chunking semantic instead of purely character-based.
5. Replace keyword-only domain gating with a classifier or better routing logic.
6. Add a startup check that validates Ollama and Qdrant connectivity.
