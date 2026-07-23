import os
import threading
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchAny, PayloadSchemaType, PointStruct, VectorParams

from app.constants import ADMIN_ROLE
from app.services.embedding_service import embedding_dimension

COLLECTION_NAME = "enterprise_rag"

# Embedded/on-disk mode by default (persists across restarts, no server to run).
# Set QDRANT_URL to point at a real Qdrant server instead (e.g. for multi-process deployments).
QDRANT_PATH = os.getenv("QDRANT_PATH", str(Path(__file__).resolve().parents[2] / "qdrant_data"))
QDRANT_URL = os.getenv("QDRANT_URL")

_client_lock = threading.Lock()
_client: Optional[QdrantClient] = None
_collection_ready = False


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = QdrantClient(url=QDRANT_URL) if QDRANT_URL else QdrantClient(path=QDRANT_PATH)
    return _client


def ensure_collection() -> None:
    global _collection_ready
    if _collection_ready:
        return

    client = get_client()
    existing = [collection.name for collection in client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=embedding_dimension(), distance=Distance.COSINE),
        )
        client.create_payload_index(
            collection_name=COLLECTION_NAME,
            field_name="allowed_roles",
            field_schema=PayloadSchemaType.KEYWORD,
        )
    _collection_ready = True


def build_role_filter(role: Optional[str]) -> Optional[Filter]:
    """Admins bypass RBAC filtering entirely; everyone else only sees chunks tagged with their role."""
    if role is None or role == ADMIN_ROLE:
        return None
    return Filter(must=[FieldCondition(key="allowed_roles", match=MatchAny(any=[role]))])


def upsert_chunks(chunks: List[Dict[str, Any]], embeddings: List[List[float]]) -> None:
    ensure_collection()
    points = [
        PointStruct(id=chunk["chunk_id"], vector=vector, payload=chunk) for chunk, vector in zip(chunks, embeddings)
    ]
    get_client().upsert(collection_name=COLLECTION_NAME, points=points)


def vector_search(query_vector: List[float], limit: int = 10, query_filter: Optional[Filter] = None) -> List[Any]:
    ensure_collection()
    response = get_client().query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=limit,
        query_filter=query_filter,
        with_payload=True,
    )
    return response.points


def scroll_all_chunks(batch_size: int = 256) -> Iterator[Dict[str, Any]]:
    """Yield every stored chunk's payload. Used to rebuild the in-memory BM25 index on startup."""
    ensure_collection()
    client = get_client()
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION_NAME, limit=batch_size, offset=offset, with_payload=True, with_vectors=False
        )
        for point in points:
            yield point.payload
        if offset is None:
            break
