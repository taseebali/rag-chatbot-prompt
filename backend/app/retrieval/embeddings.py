import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


class OllamaEmbeddingClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: int = 45,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def embed(self, text: str) -> list[float]:
        text = text.strip()
        if not text:
            return []
        payload = self._call_embed_endpoint(text)
        vector = payload.get("embedding") or payload.get("embeddings", [[]])[0]
        if not vector:
            raise ValueError("Ollama returned empty embedding vector")
        return [float(v) for v in vector]

    def _call_embed_endpoint(self, text: str) -> dict:
        request_body = {"model": self.model, "prompt": text}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(f"{self.base_url}/api/embeddings", json=request_body)
                if response.status_code == 404:
                    response = client.post(
                        f"{self.base_url}/api/embed",
                        json={"model": self.model, "input": text},
                    )
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            logger.error(f"Embedding API call failed: {exc}")
            raise
