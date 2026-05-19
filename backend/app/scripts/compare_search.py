"""
CLI: run the same query through cosine similarity and Euclidean distance side by side.

Usage (from project root):
  PYTHONPATH=backend python -m app.scripts.compare_search "What is chain-of-thought prompting?"
"""

import argparse
import sys

from app.domain.guards import DomainGuard
from app.services.runtime import RuntimeContainer


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare cosine vs Euclidean retrieval for a prompt-engineering question.",
    )
    parser.add_argument("query", help="Question to search the knowledge base with.")
    parser.add_argument("--top-k", type=int, default=5, help="Number of chunks per method.")
    args = parser.parse_args()

    guard = DomainGuard()
    result = guard.evaluate(args.query)
    if not result.allowed:
        print(result.reason)
        sys.exit(1)

    runtime = RuntimeContainer()
    runtime.retriever.vector_store.invalidate()
    comparison = runtime.retriever.compare_methods(args.query, top_k=args.top_k)

    print(f"\nQuery: {comparison.query}\n")
    print("=" * 72)
    print("METHOD 1: COSINE SIMILARITY (higher raw score = more similar)")
    print("=" * 72)
    _print_hits(comparison.cosine, score_label="cosine")

    print("=" * 72)
    print("METHOD 2: EUCLIDEAN DISTANCE (lower raw distance = more similar)")
    print("=" * 72)
    _print_hits(comparison.euclidean, score_label="distance")

    cosine_ids = {hit.document.doc_id for hit in comparison.cosine}
    euclidean_ids = {hit.document.doc_id for hit in comparison.euclidean}
    overlap = cosine_ids & euclidean_ids
    print("=" * 72)
    print(f"Chunks in BOTH top-{args.top_k} lists: {len(overlap)}")
    if overlap:
        for doc_id in sorted(overlap):
            print(f"  - {doc_id}")
    else:
        print("  (none — the two methods ranked different chunks first)")


def _print_hits(hits, score_label: str) -> None:
    if not hits:
        print("  No results. Index your PDFs first:\n")
        print("    PYTHONPATH=backend python -m app.ingestion.bulk_index --input data/pdfs")
        return
    for rank, hit in enumerate(hits, start=1):
        doc = hit.document
        title = doc.title or doc.source_uri
        locator = doc.timestamp_or_page or doc.section or "n/a"
        print(f"\n{rank}. [{score_label}={hit.raw_score:.4f}] {title} ({locator})")
        print(f"   {doc.content[:160].strip()}...")


if __name__ == "__main__":
    main()
