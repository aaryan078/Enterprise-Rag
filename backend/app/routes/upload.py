from fastapi import APIRouter, UploadFile, File
import os

from app.ingestion.pdf_parser import extract_text_from_pdf
from app.ingestion.chunker import chunk_text
from app.retrievers.retriever import build_bm25_index, persist_chunks

router = APIRouter()

UPLOAD_DIR = "uploads"


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):

    file_path = os.path.join(UPLOAD_DIR, file.filename)

    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    extracted_text = extract_text_from_pdf(file_path)

    chunks = chunk_text(extracted_text)

    persist_chunks(chunks)
    build_bm25_index(chunks)

    return {
        "filename": file.filename,
        "chunks_stored": len(chunks),
        "semantic_model": "cross-encoder/ms-marco-MiniLM-L-12-v2",
        "message": "Chunks indexed locally for hybrid search",
        "features": ["semantic search", "keyword search (BM25)", "cross-encoder reranking"]
    }