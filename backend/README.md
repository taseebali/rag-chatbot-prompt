# Backend module

See the [project README](../README.md) for full Mac setup instructions.

Quick start from repo root:

```bash
source venv/bin/activate
PYTHONPATH=backend python -m app.ingestion.bulk_index --input data/pdfs
uvicorn app.main:app --app-dir backend --reload
```

Key modules:

- `retrieval/similarity.py` — cosine and Euclidean implementations
- `retrieval/retriever.py` — `DualMethodRetriever` used by the API
- `scripts/compare_search.py` — terminal comparison tool
