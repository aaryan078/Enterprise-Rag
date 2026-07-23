import os
import threading
from typing import List, Optional

from sentence_transformers import CrossEncoder

# Small, CPU-friendly cross-encoder. Swap for cross-encoder/ms-marco-MiniLM-L-12-v2 or
# BAAI/bge-reranker-base/large via env var if running on a GPU.
RERANKER_MODEL_NAME = os.getenv("RERANKER_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2")

_model_lock = threading.Lock()
_model: Optional[CrossEncoder] = None


def _get_model() -> CrossEncoder:
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = CrossEncoder(RERANKER_MODEL_NAME, device="cpu")
    return _model


def rerank(query: str, candidates: List[str]) -> List[float]:
    """Score each (query, candidate) pair. Higher = more relevant. Raw cross-encoder logits, not bounded [0,1]."""
    if not candidates:
        return []
    pairs = [(query, candidate) for candidate in candidates]
    scores = _get_model().predict(pairs)
    return [float(score) for score in scores]
