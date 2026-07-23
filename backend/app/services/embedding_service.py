import os
import threading
from typing import List, Optional

from sentence_transformers import SentenceTransformer

# BGE models are asymmetric: passages are embedded as-is, but queries need this instruction
# prefix prepended to retrieve well against them.
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5")
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

_model_lock = threading.Lock()
_model: Optional[SentenceTransformer] = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu")
    return _model


def embedding_dimension() -> int:
    return _get_model().get_sentence_embedding_dimension()


def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Embed passage/document chunks."""
    if not texts:
        return []
    vectors = _get_model().encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)
    return vectors.tolist()


def encode_query(query: str) -> List[float]:
    """Embed a user query for retrieval against passage embeddings."""
    vector = _get_model().encode(QUERY_INSTRUCTION + query, normalize_embeddings=True)
    return vector.tolist()
