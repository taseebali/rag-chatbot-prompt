#!/usr/bin/env bash
# Index PDFs + videos (transcribes new videos with Whisper).
# Usage: ./scripts/index_all.sh

set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d "$ROOT/venv" ]]; then
  echo "Create venv first: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

source "$ROOT/venv/bin/activate"
export PYTHONPATH=backend

echo "Indexing PDFs and videos under data/ …"
python -m app.ingestion.bulk_index

echo ""
echo "Done. Start the chat with: ./scripts/start.sh"
