import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from rank_bm25 import BM25Okapi

# Global BM25 index (built from uploaded chunks and restored on startup)
bm25_index = None
chunks_list = []
STORAGE_PATH = Path(__file__).resolve().parents[2] / "uploads" / "indexed_chunks.json"

STOPWORDS = {
    "a",
    "an",
    "and",
    "about",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "me",
    "of",
    "on",
    "or",
    "tell",
    "that",
    "the",
    "this",
    "to",
    "what",
    "who",
    "with",
}


def _sigmoid(values):
    return 1 / (1 + np.exp(-values))


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", text.lower())


def _content_tokens(text: str) -> List[str]:
    return [token for token in _tokenize(text) if token not in STOPWORDS]


def _local_similarity_score(query: str, document: str) -> float:
    query_tokens = set(_content_tokens(query))
    document_tokens = set(_content_tokens(document))

    if not query_tokens or not document_tokens:
        return 0.0

    overlap = len(query_tokens & document_tokens) / len(query_tokens)
    ratio = SequenceMatcher(None, query.lower(), document.lower()).ratio()

    exact_phrase_boost = 0.2 if query.lower().strip() in document.lower() else 0.0
    token_presence_boost = 0.15 if any(token in document_tokens for token in query_tokens) else 0.0

    score = 0.6 * overlap + 0.25 * ratio + exact_phrase_boost + token_presence_boost
    return float(min(score, 1.0))


def persist_chunks(chunks: List[str]):
    STORAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORAGE_PATH.write_text(json.dumps(chunks, ensure_ascii=True), encoding="utf-8")


def load_persisted_chunks() -> List[str]:
    if not STORAGE_PATH.exists():
        return []

    try:
        chunks = json.loads(STORAGE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []

    if not isinstance(chunks, list):
        return []

    cleaned_chunks = [chunk for chunk in chunks if isinstance(chunk, str) and chunk.strip()]
    if cleaned_chunks:
        build_bm25_index(cleaned_chunks)
    return cleaned_chunks


def rerank_results(query: str, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Re-rank search results using a local similarity scorer.
    
    Args:
        query: User's search query
        results: Initial results from hybrid search
    
    Returns:
        Re-ranked results with local reranker scores
    """
    try:
        if not results:
            return results

        for result in results:
            result["reranker_score"] = _local_similarity_score(query, result["text"])

        reranked = sorted(
            results,
            key=lambda item: (item["reranker_score"], item.get("combined_score", 0)),
            reverse=True,
        )

        return reranked

    except Exception as e:
        print(f"❌ Re-ranking error: {e}")
        return sorted(results, key=lambda x: x.get("combined_score", 0), reverse=True)


def build_bm25_index(chunks: List[str]):
    """
    Build BM25 index for keyword search
    This is called after each PDF upload
    """
    global bm25_index, chunks_list

    try:
        tokenized_chunks = [_tokenize(chunk) for chunk in chunks if chunk.strip()]
        normalized_chunks = [chunk for chunk in chunks if chunk.strip()]
        if not tokenized_chunks:
            bm25_index = None
            chunks_list = []
            return
        bm25_index = BM25Okapi(tokenized_chunks)
        chunks_list = normalized_chunks
    except Exception as e:
        print(f"Error building BM25 index: {e}")


def semantic_search(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Local similarity search over indexed chunks.
    """
    try:
        if not chunks_list:
            return []

        semantic_scores = [_local_similarity_score(query, chunk) for chunk in chunks_list]

        top_indices = sorted(
            range(len(semantic_scores)),
            key=lambda index: float(semantic_scores[index]),
            reverse=True,
        )[:limit]

        return [
            {
                "text": chunks_list[index],
                "score": float(semantic_scores[index]),
                "search_type": "semantic",
            }
            for index in top_indices
        ]
    except Exception as e:
        print(f"Semantic search error: {e}")
        return []


def keyword_search(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Keyword search using BM25
    Finds exact keyword matches and variations
    """
    global bm25_index, chunks_list

    try:
        if bm25_index is None or not chunks_list:
            return []

        tokenized_query = _tokenize(query)
        scores = bm25_index.get_scores(tokenized_query)

        top_indices = sorted(
            range(len(scores)), 
            key=lambda i: scores[i], 
            reverse=True
        )[:limit]
        
        keyword_results = []
        for idx in top_indices:
            if scores[idx] > 0:  # Only include if there's a match
                keyword_results.append({
                    "text": chunks_list[idx],
                    "score": scores[idx],
                    "search_type": "keyword"
                })
        
        return keyword_results
    except Exception as e:
        print(f"Keyword search error: {e}")
        return []


def hybrid_search(query: str, semantic_weight: float = 0.7, keyword_weight: float = 0.3, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Hybrid search combining local similarity + keyword search, then local reranking.
    
    Pipeline:
    1. Local similarity search
    2. Keyword search (BM25)
    3. Combine results (remove duplicates)
    4. Re-rank with local similarity scorer
    5. Return top results
    
    Args:
        query: User's search query
        semantic_weight: Weight for semantic search (0-1)
        keyword_weight: Weight for keyword search (0-1)
        limit: Number of results to return
    
    Returns:
        List of re-ranked results with multiple score types
    """
    # Get results from both methods
    semantic_results = semantic_search(query, limit=limit * 2)
    keyword_results = keyword_search(query, limit=limit * 2)
    
    # Create a combined dictionary to avoid duplicates
    combined = {}
    
    # Add semantic results
    for result in semantic_results:
        text = result["text"]
        if text not in combined:
            combined[text] = {"text": text, "semantic_score": 0, "keyword_score": 0, "search_types": set()}
        combined[text]["semantic_score"] = result["score"]
        combined[text]["search_types"].add("semantic")
    
    # Add keyword results
    for result in keyword_results:
        text = result["text"]
        if text not in combined:
            combined[text] = {"text": text, "semantic_score": 0, "keyword_score": 0, "search_types": set()}
        combined[text]["keyword_score"] = min(result["score"] / 10.0, 1.0)
        combined[text]["search_types"].add("keyword")
    
    # Calculate initial combined score (before re-ranking)
    initial_results = []
    for text, data in combined.items():
        combined_score = (
            data["semantic_score"] * semantic_weight +
            data["keyword_score"] * keyword_weight
        )
        
        initial_results.append({
            "text": text,
            "combined_score": combined_score,
            "semantic_score": data["semantic_score"],
            "keyword_score": data["keyword_score"],
            "search_types": list(data["search_types"])
        })
    
    reranked_results = rerank_results(query, initial_results)
    return reranked_results[:limit]


def search_documents(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Main search function - uses hybrid search
    Returns both semantic and keyword matches
    """
    return hybrid_search(query, semantic_weight=0.7, keyword_weight=0.3, limit=limit)