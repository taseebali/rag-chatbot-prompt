# Prompt Engineering RAG

A readable **Retrieval-Augmented Generation (RAG)** system that answers questions about **prompt engineering** using **PDF papers** and **videos**, with two similarity-search methods you can compare side by side.

## What it does

1. **Ingest** — PDFs and videos are turned into text (Whisper transcribes videos), chunked, and embedded with [Ollama](https://ollama.com).
2. **Store** — Vectors live in [Qdrant](https://qdrant.tech) (local Docker).
3. **Retrieve** — Your question is matched to chunks (cosine or Euclidean).
4. **Generate** — The LLM answers using retrieved evidence and lists **which PDFs/videos** were used.

## Data folders

```
data/
├── pdfs/          ← research papers (.pdf)
└── video/         ← lesson videos (.mp4) — transcribed automatically
```

(`data/videos/` is also supported if you prefer that name.)

## Run every time you close the laptop (quick start)

After a restart or when things were closed, run these **in order**:

```bash
cd ~/Desktop/RAG-System-Prompt-Engineering-base
chmod +x scripts/*.sh    # only needed once

# 1) Start Ollama — open the Ollama app from Applications (menu-bar icon)
# 2) Start Docker Desktop (for Qdrant)

# 3) Start the chat API
./scripts/start.sh
```

Open **http://127.0.0.1:8000** in your browser.

| What you closed | What to do |
|-----------------|------------|
| Terminal only | `./scripts/start.sh` |
| Ollama app | Open **Ollama** from Applications (wait until running) |
| Docker | Open **Docker Desktop**, then `./scripts/start.sh` |
| Added new PDFs/videos | `./scripts/index_all.sh` then `./scripts/start.sh` |

**Manual alternative** (same steps):

```bash
source venv/bin/activate
open -a Ollama                    # or click Ollama in Applications
docker start qdrant               # or: docker run -d --name qdrant -p 6333:6333 qdrant/qdrant
export PYTHONPATH=backend
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

---

## First-time setup on Mac

### 1. Prerequisites (install once)

| Tool | Install |
|------|---------|
| **Python 3.11+** | `brew install python` |
| **Ollama** | [ollama.com/download](https://ollama.com/download) |
| **Docker Desktop** | [docker.com](https://www.docker.com/products/docker-desktop/) |
| **ffmpeg** (for videos) | `brew install ffmpeg` |

### 2. Project setup

```bash
cd ~/Desktop/RAG-System-Prompt-Engineering-base
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

ollama pull nomic-embed-text
ollama pull llama3.1:8b

docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
```

### 3. Index PDFs + videos

```bash
chmod +x scripts/*.sh
./scripts/index_all.sh
```

- **PDFs** are parsed and embedded.
- **Videos** are **transcribed with Whisper** the first time (saved as `.txt` next to each `.mp4`, so re-runs are fast).

Example: `data/video/Prompt engineering essentials.mp4` → `Prompt engineering essentials.txt`

### 4. Start chatting

```bash
./scripts/start.sh
```

---

## Videos

Supported formats: `.mp4`, `.mov`, `.m4v`, `.webm`, `.mkv`

1. Put files in `data/video/` (or `data/videos/`).
2. Run `./scripts/index_all.sh`.
3. Ask questions — answers can cite **video timestamps** (e.g. `2:15`) as well as PDF pages.

Whisper model (default `base`) can be changed in `.env`:

```
RAG_WHISPER_MODEL=small
```

Larger models are more accurate but slower on Mac.

---

## Project layout

```
.
├── scripts/
│   ├── start.sh       ← run after every restart
│   └── index_all.sh   ← index new PDFs/videos
├── data/
│   ├── pdfs/
│   └── video/
└── backend/app/
    ├── ingestion/
    │   ├── transcription.py      ← Whisper
    │   └── loaders/media_transcript_loader.py
    └── ...
```

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Web UI |
| POST | `/chat` | Grounded answer + source documents |
| POST | `/chat/compare` | Cosine vs Euclidean comparison |
| POST | `/ingest` | Index files via API |

## Configuration

Copy `.env.example` to `.env`. Key options:

- `RAG_DATA_DIRS` — folders to scan (default: `data/pdfs,data/video,data/videos`)
- `RAG_WHISPER_MODEL` — `tiny`, `base`, `small`, …
- `RAG_ENABLE_VIDEO_TRANSCRIPTION` — set `false` to only use existing `.txt` transcripts

## Troubleshooting (Mac)

| Problem | Fix |
|---------|-----|
| Ollama connection refused | Open the **Ollama** app; `ollama list` |
| Qdrant errors | Start **Docker Desktop**; `docker start qdrant` |
| Video indexing fails | `brew install ffmpeg`; `pip install faster-whisper` |
| No video answers | Run `./scripts/index_all.sh` after adding videos |
| Slow video first index | Whisper runs once; `.txt` cache is reused |

## License

Use and adapt for learning and coursework.
