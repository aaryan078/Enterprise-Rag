import math
import re
import threading
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from app.constants import ADMIN_ROLE
from app.services.embedding_service import encode_query
from app.services.reranker_service import rerank
from app.vectorstore.qdrant_db import build_role_filter, scroll_all_chunks, vector_search

RRF_K = 60  # standard reciprocal-rank-fusion damping constant

_index_lock = threading.Lock()
bm25_index = None
chunks_list: List[Dict[str, Any]] = []

STOPWORDS = {
    "a", "an", "and", "about", "are", "as", "at", "be", "by", "for", "from", "how",
    "in", "is", "it", "me", "of", "on", "or", "tell", "that", "the", "this", "to",
    "what", "who", "with",
}


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", text.lower())


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _build_bm25(chunks: List[Dict[str, Any]]) -> None:
    global bm25_index, chunks_list
    valid_chunks = [chunk for chunk in chunks if chunk.get("text", "").strip()]
    if not valid_chunks:
        bm25_index = None
        chunks_list = []
        return

    tokenized = [_tokenize(chunk["text"]) for chunk in valid_chunks]
    bm25_index = BM25Okapi(tokenized)
    chunks_list = valid_chunks


def rebuild_index_from_store() -> None:
    """Rebuild the in-memory BM25 index from Qdrant (the single source of truth) on startup."""
    with _index_lock:
        _build_bm25(list(scroll_all_chunks()))


def add_chunks(chunks: List[Dict[str, Any]]) -> None:
    """Fold newly-uploaded chunks into the BM25 index without waiting for a restart."""
    with _index_lock:
        _build_bm25(chunks_list + chunks)


def _strip_text(chunk: Dict[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in chunk.items() if key != "text"}


def semantic_search(query: str, limit: int = 10, role: Optional[str] = None) -> List[Dict[str, Any]]:
    query_vector = encode_query(query)
    results = vector_search(query_vector, limit=limit, query_filter=build_role_filter(role))
    return [
        {
            "chunk_id": result.payload.get("chunk_id", str(result.id)),
            "text": result.payload.get("text", ""),
            "metadata": _strip_text(result.payload),
            "score": float(result.score),
            "search_type": "semantic",
        }
        for result in results
    ]


def _is_authorized(chunk: Dict[str, Any], role: Optional[str]) -> bool:
    if role is None or role == ADMIN_ROLE:
        return True
    return role in chunk.get("allowed_roles", [])


def keyword_search(query: str, limit: int = 10, role: Optional[str] = None) -> List[Dict[str, Any]]:
    if bm25_index is None or not chunks_list:
        return []

    scores = bm25_index.get_scores(_tokenize(query))
    ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []
    for index in ranked_indices:
        if scores[index] <= 0 or len(results) >= limit:
            break
        chunk = chunks_list[index]
        if not _is_authorized(chunk, role):
            continue
        results.append(
            {
                "chunk_id": chunk.get("chunk_id"),
                "text": chunk["text"],
                "metadata": _strip_text(chunk),
                "score": float(scores[index]),
                "search_type": "keyword",
            }
        )
    return results


def _reciprocal_rank_fusion(result_lists: List[List[Dict[str, Any]]], limit: int) -> List[Dict[str, Any]]:
    fused: Dict[str, Dict[str, Any]] = {}

    for results in result_lists:
        for rank_index, item in enumerate(results):
            key = item.get("chunk_id") or item["text"]
            if key not in fused:
                fused[key] = {**item, "rrf_score": 0.0, "search_types": set()}
            fused[key]["rrf_score"] += 1.0 / (RRF_K + rank_index + 1)
            fused[key]["search_types"].add(item["search_type"])

    ranked = sorted(fused.values(), key=lambda item: item["rrf_score"], reverse=True)
    for item in ranked:
        item["search_types"] = sorted(item["search_types"])
    return ranked[:limit]


def hybrid_search(
    query: str, limit: int = 5, candidate_pool: int = 20, role: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Pipeline: vector search + BM25 keyword search (both RBAC-filtered) -> reciprocal rank fusion
    -> cross-encoder rerank.
    """
    semantic_results = semantic_search(query, limit=candidate_pool, role=role)
    keyword_results = keyword_search(query, limit=candidate_pool, role=role)

    fused = _reciprocal_rank_fusion([semantic_results, keyword_results], limit=candidate_pool)
    if not fused:
        return []

    reranker_scores = rerank(query, [item["text"] for item in fused])
    for item, score in zip(fused, reranker_scores):
        item["reranker_score"] = score
        item["confidence"] = _sigmoid(score)

    fused.sort(key=lambda item: item["reranker_score"], reverse=True)
    return fused[:limit]


def search_documents(query: str, limit: int = 5, role: Optional[str] = None) -> List[Dict[str, Any]]:
    return hybrid_search(query, limit=limit, role=role)
