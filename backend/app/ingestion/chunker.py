from collections.abc import Iterable

from app.models.schemas import KnowledgeDocument


def chunk_document(
    document: KnowledgeDocument,
    chunk_size: int,
    chunk_overlap: int,
) -> Iterable[KnowledgeDocument]:
    text = document.content.strip()
    if not text:
        return []

    chunks: list[KnowledgeDocument] = []
    step = max(1, chunk_size - chunk_overlap)
    start = 0
    index = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunk_text = text[start:end]
        chunk_doc = document.model_copy(
            update={
                "doc_id": f"{document.doc_id}::chunk-{index}",
                "content": chunk_text,
                "metadata": {
                    **document.metadata,
                    "chunk_index": index,
                    "char_start": start,
                    "char_end": end,
                },
            }
        )
        chunks.append(chunk_doc)
        if end >= len(text):
            break
        start += step
        index += 1
    return chunks
