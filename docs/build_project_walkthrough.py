from __future__ import annotations

import html
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs"
HTML_OUT = OUT_DIR / "PromptRAG_Project_Code_Walkthrough.html"


CODE_FILES = [
    "README.md",
    "backend/README.md",
    ".env.example",
    "requirements.txt",
    "scripts/start.sh",
    "scripts/index_all.sh",
    "scripts/start.ps1",
    "scripts/index_all.ps1",
    "scripts/reset_qdrant_and_reindex.ps1",
    "backend/app/__init__.py",
    "backend/app/main.py",
    "backend/app/core/config.py",
    "backend/app/models/schemas.py",
    "backend/app/domain/guards.py",
    "backend/app/services/runtime.py",
    "backend/app/api/chat.py",
    "backend/app/api/ingest.py",
    "backend/app/ingestion/bulk_index.py",
    "backend/app/ingestion/pipeline.py",
    "backend/app/ingestion/chunker.py",
    "backend/app/ingestion/transcription.py",
    "backend/app/ingestion/loaders/pdf_loader.py",
    "backend/app/ingestion/loaders/slides_loader.py",
    "backend/app/ingestion/loaders/media_transcript_loader.py",
    "backend/app/retrieval/embeddings.py",
    "backend/app/retrieval/indexer.py",
    "backend/app/retrieval/vector_store.py",
    "backend/app/retrieval/similarity.py",
    "backend/app/retrieval/retriever.py",
    "backend/app/generation/answerer.py",
    "backend/app/generation/citations.py",
    "backend/app/scripts/compare_search.py",
    "backend/app/eval/metrics.py",
    "backend/app/eval/queries.json",
    "backend/app/ui/index.html",
]


PROJECT_TREE = """
PromptRAG/
  README.md                         Project overview and run instructions.
  requirements.txt                  Python dependency list.
  .env.example                      Optional runtime configuration.
  scripts/                          Shell/PowerShell commands for starting and indexing.
  data/
    pdfs/                           Source PDFs that become RAG knowledge.
    video/                          Source videos that Whisper transcribes.
    videos/                         Alternative supported video folder.
  backend/
    README.md                       Backend-specific quick notes.
    app/
      main.py                       FastAPI application entry point.
      core/                         Configuration.
      models/                       Pydantic request/response/data schemas.
      domain/                       Domain guardrails.
      services/                     Runtime dependency wiring.
      api/                          HTTP route handlers.
      ingestion/                    File loading, transcription, chunking, embedding, indexing.
      retrieval/                    Embeddings, Qdrant access, vector cache, similarity search.
      generation/                   Grounded answer generation and citation formatting.
      scripts/                      Developer CLI helpers.
      eval/                         Small evaluation helpers and sample queries.
      ui/                           Browser-based single-page chat interface.
"""


EXPLANATIONS: dict[str, list[tuple[str, str]]] = {
    "backend/app/main.py": [
        ("Imports", "FastAPI builds the HTTP app; FileResponse serves the static HTML UI. The chat and ingest routers are imported so the app can attach them under URL prefixes."),
        ("app = FastAPI(...)", "Creates the application object and attaches title, version, and description metadata. Uvicorn loads this object when the server starts."),
        ("include_router", "Mounts chat routes under /chat and ingestion routes under /ingest. This keeps HTTP endpoints thin and separated by feature."),
        ("GET /", "Returns backend/app/ui/index.html, so opening http://127.0.0.1:8000 shows the browser UI."),
        ("GET /health", "Provides a tiny liveness endpoint for checking whether the API process is up."),
    ],
    "backend/app/core/config.py": [
        ("Settings model", "Centralizes configurable values: app mode, chunking, retrieval threshold, Ollama settings, Qdrant settings, Whisper settings, and data directories."),
        ("BaseSettings", "Pydantic reads environment variables with the RAG_ prefix, so RAG_QDRANT_URL overrides qdrant_url without changing code."),
        ("resolved_data_dirs", "Turns the comma-separated RAG_DATA_DIRS string into Path objects used by bulk indexing."),
        ("get_settings", "lru_cache makes configuration a singleton. The app reads settings once and reuses the same object."),
    ],
    "backend/app/models/schemas.py": [
        ("SourceType", "Enumerates supported source categories: PDF, slides, video, audio, and text."),
        ("KnowledgeDocument", "The core internal document unit. Every page, slide, transcript segment, and chunk becomes this shape."),
        ("Citation", "Represents a user-visible source citation with file name, locator, snippet, and chunk count."),
        ("Ingest models", "Define the payload accepted by /ingest and the summary returned after loading, chunking, embedding, and upserting."),
        ("Chat models", "Define chat input, chat output, retrieval method selection, and compare-method output."),
    ],
    "backend/app/services/runtime.py": [
        ("RuntimeContainer", "Wires external dependencies once: Qdrant client, index wrapper, Ollama embedder, vector cache, guard, retriever, answerer, and ingestion pipeline."),
        ("Why it matters", "API routes do not create their own clients. They ask FastAPI for get_runtime(), which keeps setup consistent and avoids repeated expensive initialization."),
        ("VectorStore callback", "The ingestion pipeline receives vector_store.invalidate, so the in-memory retrieval cache is cleared after new chunks are indexed."),
        ("get_runtime", "lru_cache makes the runtime container a process-wide singleton."),
    ],
    "backend/app/domain/guards.py": [
        ("PROMPT_ENGINEERING_TERMS", "A simple allow-list of domain terms used to decide whether a query belongs to the project topic."),
        ("GuardResult", "Small dataclass returning both the boolean decision and the explanation."),
        ("DomainGuard.evaluate", "Lowercases the query, checks for any known domain token, and returns either allowed or an abstention reason."),
    ],
    "backend/app/api/chat.py": [
        ("router", "Creates a FastAPI sub-router mounted under /chat by main.py."),
        ("POST /chat", "Evaluates the domain guard, retrieves chunks with the requested method, asks the answer generator to produce a grounded response, and returns ChatResponse."),
        ("Abstention path", "If the query is out-of-domain, the route returns a response with no citations, grounded=false, and abstained=true."),
        ("POST /chat/compare", "Runs both cosine and Euclidean retrieval and returns side-by-side hit lists plus overlapping document IDs."),
        ("_to_schema_hit", "Converts internal ScoredChunk objects into API-safe RetrievalHit responses with snippets and scores."),
    ],
    "backend/app/api/ingest.py": [
        ("router", "Creates the /ingest route group."),
        ("POST /ingest", "Accepts an IngestRequest, pulls the shared pipeline from runtime, runs ingestion, and returns IngestResponse."),
    ],
    "backend/app/ingestion/bulk_index.py": [
        ("Purpose", "This command-line indexer scans data folders, filters supported files, skips unchanged files using a manifest, and calls the pipeline."),
        ("SUPPORTED_SUFFIXES", "Maps file extensions to SourceType values so the rest of the app can choose the correct loader."),
        ("Manifest", "data/.index_manifest.json stores each file's modification-time-and-size signature. If unchanged, the file is skipped on later runs."),
        ("Sidecar transcript skip", "If video.mp4 has video.txt, the text file is treated as cache and not indexed as a separate source."),
        ("main", "Builds QdrantIndex, OllamaEmbeddingClient, and IngestionPipeline directly because this is a CLI path, not a FastAPI route."),
    ],
    "backend/app/ingestion/pipeline.py": [
        ("Pipeline role", "Turns input sources into indexed vectors. It is the center of the ingestion workflow."),
        ("ingest", "Chooses chunk size, loads each source, chunks parsed documents, embeds chunks, upserts vectors, invalidates retrieval cache, and returns counts/warnings."),
        ("_load_source", "Dispatches by SourceType: PDF loader, slides loader, media transcript loader, or plain text fallback."),
        ("_embed_and_upsert", "Processes chunks in batches, calls Ollama for embeddings, creates the Qdrant collection on the first successful vector, and upserts points."),
    ],
    "backend/app/ingestion/chunker.py": [
        ("chunk_document", "Splits long text into overlapping character windows. Overlap keeps context from being lost at chunk boundaries."),
        ("model_copy", "Copies the original KnowledgeDocument but changes doc_id, content, and chunk metadata for each chunk."),
    ],
    "backend/app/ingestion/transcription.py": [
        ("transcript_cache_path", "Replaces the media suffix with .txt so Prompt engineering essentials.mp4 caches as Prompt engineering essentials.txt."),
        ("ensure_transcript", "Returns the cached transcript if present; otherwise transcribes the media and writes the cache."),
        ("transcribe_file", "Uses faster-whisper and ffmpeg to produce timestamped transcript lines."),
        ("_format_timestamp", "Converts seconds into M:SS or H:MM:SS for readable citations."),
    ],
    "backend/app/ingestion/loaders/pdf_loader.py": [
        ("load_pdf", "Uses pypdf to extract each page into a KnowledgeDocument with page metadata."),
        ("Fallback", "If pypdf extraction fails, it attempts to read the file as text, which is useful for tests or text-like stand-ins."),
    ],
    "backend/app/ingestion/loaders/slides_loader.py": [
        ("load_slides", "Supports pptx directly and reuses the PDF loader for slide decks saved as PDF."),
        ("_load_pptx", "Walks every slide and every shape, collecting shape.text into one document per slide."),
    ],
    "backend/app/ingestion/loaders/media_transcript_loader.py": [
        ("load_media_transcript", "Ensures a transcript exists, reads it, segments timestamped lines, and returns one KnowledgeDocument per segment."),
        ("_segment_transcript", "Looks for lines beginning with [timestamp] and stores the timestamp for citation display."),
    ],
    "backend/app/retrieval/embeddings.py": [
        ("OllamaEmbeddingClient", "A small adapter around Ollama's embedding HTTP API."),
        ("embed", "Strips empty text, calls Ollama, accepts either old /api/embeddings or newer /api/embed response shapes, and returns floats."),
        ("embed_many", "Loops over embed one text at a time."),
    ],
    "backend/app/retrieval/indexer.py": [
        ("QdrantIndex", "Wraps Qdrant operations so the rest of the app does not depend on Qdrant payload details."),
        ("ensure_collection", "Creates the collection only if it does not exist, using the vector size discovered from the first embedding."),
        ("upsert_chunks", "Converts KnowledgeDocument objects and vectors into Qdrant PointStructs with stable UUIDs."),
        ("search", "Queries Qdrant directly and converts payloads back into KnowledgeDocument objects."),
        ("_stable_point_id", "Uses uuid5(source_uri::doc_id), so rerunning indexing overwrites the same logical chunk instead of creating duplicates."),
    ],
    "backend/app/retrieval/vector_store.py": [
        ("Purpose", "Loads all Qdrant vectors into memory so cosine and Euclidean search can be computed locally with NumPy."),
        ("ensure_loaded", "Lazy-loads on first use and returns whether any vectors exist."),
        ("_load_from_qdrant", "Scrolls Qdrant in pages of 256 points, collecting payloads and vectors into parallel lists."),
        ("invalidate", "Clears the cache after ingestion so the next query reloads fresh vectors."),
    ],
    "backend/app/retrieval/similarity.py": [
        ("cosine_similarity", "Computes dot product divided by vector magnitudes. Higher is better."),
        ("euclidean_distance", "Computes straight-line distance between query vector and every document vector. Lower is better."),
        ("rank_documents", "Sorts descending for cosine and ascending for Euclidean, then returns the top_k indices and scores."),
    ],
    "backend/app/retrieval/retriever.py": [
        ("Dataclasses", "RetrievalResult, ScoredChunk, and MethodComparison keep retrieval outputs explicit and easy to serialize later."),
        ("retrieve", "Embeds the query, searches in-memory if possible, otherwise falls back to Qdrant cosine search."),
        ("compare_methods", "Embeds once, then ranks the same vector set by both cosine and Euclidean for demonstration."),
        ("_search_in_memory", "Converts lists to NumPy arrays, computes scores, ranks them, and wraps results with display-friendly scores."),
    ],
    "backend/app/generation/answerer.py": [
        ("generate", "Refuses to answer when retrieval evidence is missing or below threshold, otherwise builds citations and asks Ollama to answer from evidence."),
        ("_generate_with_ollama", "Posts a grounded prompt to Ollama /api/generate. If Ollama fails, the app still returns a fallback evidence summary."),
        ("_build_grounded_prompt", "Constrains the model: answer only from evidence, cite source numbers, and do not manually append sources."),
        ("_compose_grounded_answer", "Fallback response that quotes snippets from the top retrieved chunks."),
    ],
    "backend/app/generation/citations.py": [
        ("document_name", "Extracts a human-readable file name from source_uri."),
        ("build_citations", "Groups chunks by source file so the UI shows one citation per document instead of one per chunk."),
        ("format_sources_footer", "Appends a clear source list to the answer body."),
        ("_page_sort_key", "Sorts page-like locators numerically when possible."),
    ],
    "backend/app/ui/index.html": [
        ("HTML", "Defines the page structure: query input, retrieval method selector, Ask button, Compare button, chat area, and comparison panels."),
        ("CSS", "Creates a dark, compact interface with cards, responsive compare columns, answer bubbles, and citation boxes."),
        ("JavaScript bindings", "Stores DOM references for the input, buttons, chat log, and compare result containers."),
        ("ask()", "Posts JSON to /chat, renders the answer, and renders citations from the response."),
        ("compare()", "Posts JSON to /chat/compare and fills the cosine and Euclidean result panels."),
    ],
    "backend/app/scripts/compare_search.py": [
        ("Purpose", "A terminal version of the compare feature. Useful for demonstrations without the browser UI."),
        ("main", "Parses query and top_k, validates domain, creates RuntimeContainer, invalidates vector cache, runs comparison, and prints both rankings."),
    ],
    "backend/app/eval/metrics.py": [
        ("Metrics", "Tiny scoring helpers for checking whether a ChatResponse has citations, is grounded, and abstains when expected."),
    ],
    "backend/app/eval/queries.json": [
        ("Sample set", "A small manually curated list of in-domain and out-of-domain questions for evaluation or demos."),
    ],
    "scripts/start.sh": [
        ("Mac startup script", "Checks Ollama, starts Qdrant through Docker, activates venv, sets PYTHONPATH, and launches Uvicorn."),
    ],
    "scripts/index_all.sh": [
        ("Mac indexing script", "Activates venv, sets PYTHONPATH, and runs python -m app.ingestion.bulk_index."),
    ],
    "scripts/start.ps1": [
        ("Windows startup script", "PowerShell equivalent of start.sh. It checks Ollama, starts Qdrant, activates .venv or venv, and runs Uvicorn."),
    ],
    "scripts/index_all.ps1": [
        ("Windows indexing script", "Activates .venv or venv, sets PYTHONPATH, and runs the bulk indexer."),
    ],
    "scripts/reset_qdrant_and_reindex.ps1": [
        ("Reset script", "Deletes the configured Qdrant collection, removes the local manifest, and re-indexes all files from scratch."),
    ],
}


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def slug(text: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "-" for ch in text).strip("-")


def read_file(path: str) -> str:
    full = ROOT / path
    if not full.exists():
        return ""
    return full.read_text(encoding="utf-8", errors="replace")


def source_listing(path: str) -> str:
    text = read_file(path)
    if text == "":
        return "<p class='muted'>File is empty or not present in this workspace.</p>"
    rows = []
    for idx, line in enumerate(text.splitlines(), start=1):
        rows.append(
            f"<tr><td class='ln'>{idx}</td><td><code>{esc(line) or ' '}</code></td></tr>"
        )
    return "<table class='code'>" + "\n".join(rows) + "</table>"


def explanation_block(path: str) -> str:
    entries = EXPLANATIONS.get(path)
    if not entries:
        return "<p>This file is supporting material. Read it together with the source listing below.</p>"
    items = []
    for title, body in entries:
        items.append(f"<li><strong>{esc(title)}.</strong> {esc(body)}</li>")
    return "<ul>" + "\n".join(items) + "</ul>"


def data_inventory() -> str:
    pdfs = sorted((ROOT / "data" / "pdfs").glob("*.pdf"))
    videos = sorted(list((ROOT / "data" / "video").glob("*")) + list((ROOT / "data" / "videos").glob("*")))
    pdf_items = "".join(f"<li>{esc(p.name)}</li>" for p in pdfs)
    video_items = "".join(f"<li>{esc(p.name)}</li>" for p in videos if p.is_file())
    return f"""
    <h2 id="data-inventory">Data Inventory</h2>
    <p>The data folder is not application code, but it is the knowledge base input. The code never answers from these files directly at chat time. It first converts them into chunks, embeddings, and Qdrant points.</p>
    <h3>PDF inputs</h3>
    <ul class="columns">{pdf_items}</ul>
    <h3>Video inputs and transcript cache files</h3>
    <ul>{video_items or '<li>No files found.</li>'}</ul>
    """


def build_html() -> str:
    toc_items = []
    for path in CODE_FILES:
        toc_items.append(f"<li><a href='#{slug(path)}'>{esc(path)}</a></li>")

    file_sections = []
    for path in CODE_FILES:
        file_sections.append(
            f"""
            <section class="file-section">
              <h2 id="{slug(path)}">{esc(path)}</h2>
              <div class="explain">
                {explanation_block(path)}
              </div>
              <h3>Source Listing</h3>
              {source_listing(path)}
            </section>
            """
        )

    return dedent(
        f"""
        <!doctype html>
        <html>
        <head>
          <meta charset="utf-8">
          <title>PromptRAG Project Code Walkthrough</title>
          <style>
            @page {{ size: Letter; margin: 0.75in; }}
            body {{ font-family: Arial, sans-serif; color: #111827; line-height: 1.35; font-size: 10.5pt; }}
            h1 {{ font-size: 24pt; margin: 0 0 6pt; color: #0b2545; }}
            h2 {{ font-size: 16pt; margin: 24pt 0 8pt; color: #1f4d78; page-break-after: avoid; }}
            h3 {{ font-size: 12.5pt; margin: 14pt 0 6pt; color: #2e5d83; page-break-after: avoid; }}
            p {{ margin: 0 0 7pt; }}
            ul, ol {{ margin-top: 3pt; margin-bottom: 8pt; }}
            li {{ margin-bottom: 3pt; }}
            .subtitle {{ color: #4b5563; font-size: 12pt; margin-bottom: 18pt; }}
            .meta {{ background: #f2f4f7; border: 1px solid #d0d7de; padding: 9pt; margin: 12pt 0 16pt; }}
            .callout {{ background: #eef6ff; border-left: 4px solid #2e74b5; padding: 9pt 10pt; margin: 10pt 0; }}
            .toc {{ columns: 2; column-gap: 24pt; }}
            .toc li {{ break-inside: avoid; }}
            .diagram {{ font-family: Consolas, monospace; background: #f8fafc; border: 1px solid #d1d5db; padding: 10pt; white-space: pre-wrap; font-size: 9pt; }}
            table.matrix {{ border-collapse: collapse; width: 100%; margin: 8pt 0 12pt; page-break-inside: avoid; }}
            table.matrix th, table.matrix td {{ border: 1px solid #d1d5db; padding: 6pt; vertical-align: top; }}
            table.matrix th {{ background: #e8eef5; text-align: left; }}
            table.code {{ border-collapse: collapse; width: 100%; font-family: Consolas, monospace; font-size: 7.4pt; line-height: 1.2; margin: 5pt 0 14pt; }}
            table.code td {{ border-bottom: 1px solid #edf2f7; vertical-align: top; padding: 1.5pt 3pt; }}
            table.code .ln {{ width: 28pt; color: #6b7280; text-align: right; background: #f9fafb; }}
            code {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
            .file-section {{ page-break-before: always; }}
            .explain {{ background: #fbfdff; border: 1px solid #dce6f1; padding: 8pt 10pt; margin-bottom: 8pt; }}
            .columns {{ columns: 2; column-gap: 24pt; }}
            .muted {{ color: #6b7280; }}
          </style>
        </head>
        <body>
          <h1>PromptRAG Project Code Walkthrough</h1>
          <p class="subtitle">Presentation-ready architecture, workflow, and file-by-file source explanation.</p>
          <div class="meta">
            <p><strong>Project root:</strong> {esc(str(ROOT))}</p>
            <p><strong>Generated from workspace files:</strong> yes. Application code is read but not modified by this report builder.</p>
            <p><strong>Main runtime stack:</strong> FastAPI, Uvicorn, Pydantic, Ollama, Qdrant, NumPy, pypdf, python-pptx, faster-whisper.</p>
          </div>

          <h2>Executive Summary</h2>
          <p>This project is a Retrieval-Augmented Generation application focused on prompt engineering. It turns PDFs, videos, audio, slides, and text into small searchable knowledge chunks. Each chunk is embedded through Ollama, stored in Qdrant, retrieved by similarity search, and passed to an answer generator that produces a grounded response with citations.</p>
          <p>The most important design choice is separation of responsibilities. The API layer does HTTP only. The ingestion layer handles files. The retrieval layer handles vectors and ranking. The generation layer handles model prompting and citations. The service layer wires these pieces together. That is why the project uses several subfolders instead of two large files.</p>

          <h2>Project Structure</h2>
          <pre class="diagram">{esc(PROJECT_TREE.strip())}</pre>

          <h2>Why So Many Subfolders?</h2>
          <table class="matrix">
            <tr><th>Folder</th><th>Responsibility</th><th>Why it is separated</th></tr>
            <tr><td>api</td><td>HTTP request/response endpoints.</td><td>Keeps web routing thin and easy to test.</td></tr>
            <tr><td>core</td><td>Configuration.</td><td>Avoids hard-coded URLs, model names, thresholds, and data paths scattered through the app.</td></tr>
            <tr><td>models</td><td>Pydantic schemas.</td><td>Creates one shared contract between API, ingestion, retrieval, and generation.</td></tr>
            <tr><td>domain</td><td>Topic guardrails.</td><td>Prevents unrelated questions from entering retrieval and generation.</td></tr>
            <tr><td>services</td><td>Runtime dependency wiring.</td><td>Centralizes expensive clients such as Qdrant, Ollama, vector cache, retriever, and pipeline.</td></tr>
            <tr><td>ingestion</td><td>Load, transcribe, chunk, embed, index.</td><td>This is a separate workflow from answering questions and can run from CLI or API.</td></tr>
            <tr><td>retrieval</td><td>Embedding queries, loading vectors, scoring, ranking.</td><td>Similarity algorithms and Qdrant storage can evolve without changing route handlers.</td></tr>
            <tr><td>generation</td><td>Grounded answer prompts and citations.</td><td>Answer policy and source formatting stay independent from vector search.</td></tr>
            <tr><td>ui</td><td>Browser chat app.</td><td>The frontend can be replaced without touching backend logic.</td></tr>
          </table>

          <div class="callout">
            <strong>Could this be done in two files?</strong>
            Yes, technically. But that version would mix HTTP, config, file parsing, transcription, embeddings, Qdrant payloads, similarity math, LLM prompting, citations, and UI serving. It would be harder to explain, harder to test, and much harder to change without breaking something. The folder structure is about making each part understandable.
          </div>

          <h2>End-to-End Backend Workflow</h2>
          <h3>When you start the server</h3>
          <ol>
            <li><strong>scripts/start.sh or scripts/start.ps1</strong> checks that Ollama is reachable and Qdrant is running.</li>
            <li>The script activates the virtual environment and sets <code>PYTHONPATH=backend</code>.</li>
            <li>Uvicorn loads <code>app.main:app</code> from <code>backend/app/main.py</code>.</li>
            <li><code>main.py</code> creates the FastAPI app, mounts <code>/chat</code> and <code>/ingest</code>, and serves the UI at <code>/</code>.</li>
            <li>The first API request that depends on <code>get_runtime()</code> constructs <code>RuntimeContainer</code>.</li>
            <li><code>RuntimeContainer</code> creates Qdrant, Ollama, vector cache, guard, retriever, answerer, and ingestion pipeline objects.</li>
          </ol>

          <h3>When you ask a question</h3>
          <ol>
            <li>The browser sends <code>POST /chat</code> with the query, top_k, and retrieval method.</li>
            <li><code>DomainGuard</code> checks whether the question is about prompt engineering.</li>
            <li><code>DualMethodRetriever</code> embeds the query through Ollama.</li>
            <li><code>VectorStore</code> loads vectors from Qdrant into memory if needed.</li>
            <li>The retriever ranks chunks using cosine or Euclidean similarity.</li>
            <li><code>GroundedAnswerGenerator</code> checks whether retrieval evidence is strong enough.</li>
            <li>The answerer builds a grounded prompt and asks Ollama's generation endpoint for an answer.</li>
            <li>Citations are grouped by source file and appended to the answer.</li>
            <li>The UI renders the answer and citation cards.</li>
          </ol>

          <h3>When you index data</h3>
          <ol>
            <li><code>scripts/index_all.sh</code> or <code>scripts/index_all.ps1</code> runs <code>python -m app.ingestion.bulk_index</code>.</li>
            <li><code>bulk_index.py</code> scans configured data folders, checks supported suffixes, and skips unchanged files using a manifest.</li>
            <li><code>IngestionPipeline</code> chooses the loader: PDF, slides, media transcript, or text.</li>
            <li>Loaded documents are split into overlapping chunks.</li>
            <li>Each chunk is embedded through Ollama.</li>
            <li>The first successful embedding creates the Qdrant collection if needed.</li>
            <li>Chunks are upserted as Qdrant points with stable IDs.</li>
            <li>If indexing happens through the runtime pipeline, the vector cache is invalidated so searches reload current data.</li>
          </ol>

          <h2>Presentation Talking Points</h2>
          <ul>
            <li><strong>RAG means retrieval before generation.</strong> The app does not ask the LLM from memory alone. It retrieves evidence first.</li>
            <li><strong>Qdrant stores semantic memory.</strong> PDFs and videos become embedding vectors, and Qdrant stores them for similarity search.</li>
            <li><strong>Ollama has two roles.</strong> It creates embeddings with <code>nomic-embed-text</code> and generates answers with <code>llama3.1:8b</code>.</li>
            <li><strong>Cosine and Euclidean compare different notions of similarity.</strong> Cosine uses angle; Euclidean uses distance.</li>
            <li><strong>Citations are produced from retrieved chunks.</strong> They show exactly which documents supported the answer.</li>
            <li><strong>The architecture is layered for explanation.</strong> Each folder corresponds to a step in the RAG pipeline.</li>
          </ul>

          <h2>Table of Contents: File-by-File Guide</h2>
          <ul class="toc">
            {"".join(toc_items)}
          </ul>

          {data_inventory()}

          {"".join(file_sections)}
        </body>
        </html>
        """
    )


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    HTML_OUT.write_text(build_html(), encoding="utf-8")
    print(HTML_OUT)


if __name__ == "__main__":
    main()
