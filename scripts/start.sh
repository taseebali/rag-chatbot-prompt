#!/usr/bin/env bash
# Start everything for Prompt Engineering RAG on Mac.
# Usage: ./scripts/start.sh

set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "=== Prompt Engineering RAG ==="

# 1) Ollama (LLM + embeddings)
if ! curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
  echo "→ Starting Ollama (open the Ollama app if this hangs)…"
  open -a Ollama 2>/dev/null || true
  for _ in $(seq 1 30); do
    if curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
fi
if curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
  echo "✓ Ollama is running"
else
  echo "✗ Ollama is not reachable. Open the Ollama app from Applications, then re-run this script."
  exit 1
fi

# 2) Qdrant (vector database)
if ! curl -sf http://localhost:6333/healthz >/dev/null 2>&1; then
  echo "→ Starting Qdrant (Docker)…"
  if docker start qdrant 2>/dev/null; then
    :
  else
    docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
  fi
  sleep 2
fi
if curl -sf http://localhost:6333/healthz >/dev/null 2>&1; then
  echo "✓ Qdrant is running"
else
  echo "✗ Qdrant is not reachable. Start Docker Desktop, then re-run this script."
  exit 1
fi

# 3) Python API
if [[ ! -d "$ROOT/venv" ]]; then
  echo "✗ No venv found. Run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

source "$ROOT/venv/bin/activate"
export PYTHONPATH=backend

echo "→ API: http://127.0.0.1:8000"
echo "  Press Ctrl+C to stop the server (Ollama & Qdrant keep running)."
exec uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
