from dataclasses import dataclass
from uuid import uuid5, NAMESPACE_URL

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams

from app.models.schemas import KnowledgeDocument, SourceType


@dataclass
class SearchHit:
    document: KnowledgeDocument
    score: float


class QdrantIndex:
    def __init__(
        self,
        client: QdrantClient,
        collection_name: str,
        distance: str | Distance = Distance.COSINE,
    ) -> None:
        self.client = client
        self.collection_name = collection_name
        self.distance = self._parse_distance(distance)

    def ensure_collection(
        self,
        vector_size: int,
    ) -> None:
        collections = self.client.get_collections()
        exists = any(c.name == self.collection_name for c in collections.collections)
        if exists:
            return
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=vector_size, distance=self.distance),
        )

    def upsert_chunks(
        self,
        chunks_with_vectors: list[tuple[KnowledgeDocument, list[float]]],
    ) -> int:
        points: list[PointStruct] = []
        for doc, vector in chunks_with_vectors:
            points.append(
                PointStruct(
                    id=self._stable_point_id(doc),
                    vector=vector,
                    payload=self._to_payload(doc),
                )
            )
        if points:
            self.client.upsert(collection_name=self.collection_name, points=points)
        return len(points)

    def search(self, query_vector: list[float], top_k: int) -> list[SearchHit]:
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k,
            with_payload=True,
        )
        raw_hits = response.points or []
        return [SearchHit(document=self._from_payload(hit.payload), score=hit.score or 0.0) for hit in raw_hits]

    @staticmethod
    def _stable_point_id(doc: KnowledgeDocument) -> str:
        return str(uuid5(NAMESPACE_URL, f"{doc.source_uri}::{doc.doc_id}"))

    @staticmethod
    def _parse_distance(distance: str | Distance) -> Distance:
        if isinstance(distance, Distance):
            return distance
        normalized = distance.strip().lower()
        mapping = {
            "cosine": Distance.COSINE,
            "dot": Distance.DOT,
            "euclid": Distance.EUCLID,
            "euclidean": Distance.EUCLID,
        }
        return mapping.get(normalized, Distance.COSINE)

    @staticmethod
    def _to_payload(doc: KnowledgeDocument) -> dict:
        return {
            "doc_id": doc.doc_id,
            "source_type": doc.source_type.value,
            "source_uri": doc.source_uri,
            "title": doc.title,
            "section": doc.section,
            "timestamp_or_page": doc.timestamp_or_page,
            "content": doc.content,
            "metadata": doc.metadata,
        }

    @staticmethod
    def _from_payload(payload: dict | None) -> KnowledgeDocument:
        payload = payload or {}
        return KnowledgeDocument(
            doc_id=str(payload.get("doc_id", "")),
            source_type=SourceType(str(payload.get("source_type", SourceType.text.value))),
            source_uri=str(payload.get("source_uri", "")),
            title=payload.get("title"),
            section=payload.get("section"),
            timestamp_or_page=payload.get("timestamp_or_page"),
            content=str(payload.get("content", "")),
            metadata=dict(payload.get("metadata", {})),
        )
