"""Local text embeddings (fastembed, ONNX; no API calls, no GPU).

ADR 0007: BAAI/bge-small-en-v1.5, 384 dimensions. Policy retrieval then works
offline and in CI, and costs nothing per query.
"""

from __future__ import annotations

from functools import lru_cache

MODEL = "BAAI/bge-small-en-v1.5"
DIM = 384


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding

    return TextEmbedding(MODEL)


def embed_passages(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in _model().passage_embed(texts)]


def embed_query(text: str) -> list[float]:
    return next(iter(_model().query_embed([text]))).tolist()
