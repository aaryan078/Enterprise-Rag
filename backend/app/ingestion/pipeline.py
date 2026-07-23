from typing import Any, Dict, List

from app.ingestion.chunker import chunk_document
from app.ingestion.parsers.base import ParsedDocument
from app.retrievers.retriever import add_chunks
from app.services.embedding_service import generate_embeddings
from app.vectorstore.qdrant_db import upsert_chunks


def ingest_parsed_document(document: ParsedDocument, allowed_roles: List[str]) -> List[Dict[str, Any]]:
    """Chunk a parsed document, tag every chunk with RBAC metadata, embed, and index it."""
    chunks = chunk_document(document)
    if not chunks:
        return []

    for chunk in chunks:
        chunk["allowed_roles"] = allowed_roles

    embeddings = generate_embeddings([chunk["text"] for chunk in chunks])
    upsert_chunks(chunks, embeddings)
    add_chunks(chunks)
    return chunks
