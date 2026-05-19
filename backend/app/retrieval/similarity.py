"""
Two easy-to-explain similarity measures for vector search.

1. Cosine similarity — measures the *angle* between two vectors (0 = unrelated, 1 = identical direction).
   Good for text embeddings because it focuses on meaning direction, not vector length.

2. Euclidean distance — measures the *straight-line distance* between two points in space.
   Smaller distance = more similar. Sensitive to magnitude, so rankings can differ from cosine.
"""

import numpy as np

from app.models.schemas import SimilarityMethod


def cosine_similarity(query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
    """Return one similarity score per document (higher = more similar)."""
    query_norm = np.linalg.norm(query_vec)
    doc_norms = np.linalg.norm(doc_matrix, axis=1)
    return np.dot(doc_matrix, query_vec) / (doc_norms * query_norm + 1e-10)


def euclidean_distance(query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
    """Return one distance per document (lower = more similar)."""
    return np.linalg.norm(doc_matrix - query_vec, axis=1)


def rank_documents(
    scores: np.ndarray,
    method: SimilarityMethod,
    top_k: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Return (indices, scores) for the top-k documents.

    Cosine: pick highest scores.
    Euclidean: pick lowest distances.
    """
    if method == SimilarityMethod.cosine:
        top_indices = np.argsort(scores)[::-1][:top_k]
    else:
        top_indices = np.argsort(scores)[:top_k]
    return top_indices, scores[top_indices]
