import uuid
from typing import Any, Dict, List

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.parsers.base import ParsedDocument


def chunk_document(document: ParsedDocument, chunk_size: int = 500, chunk_overlap: int = 50) -> List[Dict[str, Any]]:
    """Split a parsed document into overlapping chunks, one page at a time, tagged with citation metadata."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks: List[Dict[str, Any]] = []
    chunk_index = 0

    for page in document.pages:
        if not page.text or not page.text.strip():
            continue

        heading = page.headings[0] if page.headings else None

        for piece in splitter.split_text(page.text):
            if not piece.strip():
                continue

            chunks.append(
                {
                    "chunk_id": str(uuid.uuid4()),
                    "doc_id": document.doc_id,
                    "filename": document.filename,
                    "source_type": document.source_type,
                    "page_number": page.page_number,
                    "chunk_index": chunk_index,
                    "text": piece,
                    "extraction_method": page.extraction_method,
                    "heading": heading,
                }
            )
            chunk_index += 1

    return chunks
