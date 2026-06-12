import json
import math
import os

from google import genai

_EMBED_MODEL = "gemini-embedding-001"
_DEFAULT_INDEX = "rag/index.json"


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class Retriever:
    def __init__(self, index_path: str = _DEFAULT_INDEX):
        self._index_path = index_path
        self._chunks: list[str] = []
        self._embeddings: list[list[float]] = []
        self._client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not os.path.exists(self._index_path):
            raise FileNotFoundError(
                f"RAG index not found at '{self._index_path}'. Run: python -m rag.ingest --file <path-to-handbook>"
            )
        with open(self._index_path, encoding="utf-8") as f:
            data = json.load(f)
        self._chunks = data["chunks"]
        self._embeddings = data["embeddings"]
        self._loaded = True

    def query(self, question: str, top_k: int = 5) -> list[str]:
        self._ensure_loaded()
        result = self._client.models.embed_content(
            model=_EMBED_MODEL,
            contents=[question],
        )
        query_embedding = result.embeddings[0].values

        scores = [(_cosine_similarity(query_embedding, emb), i) for i, emb in enumerate(self._embeddings)]
        scores.sort(reverse=True)
        return [self._chunks[i] for _, i in scores[:top_k]]
