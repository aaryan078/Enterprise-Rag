import os
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.ingestion.parsers.csv_parser import CSVParser
from app.ingestion.parsers.json_parser import JSONParser
from app.ingestion.parsers.pdf_parser import PDFParser
from app.ingestion.pipeline import ingest_parsed_document
from app.services.embedding_service import EMBEDDING_MODEL_NAME

router = APIRouter()

UPLOAD_DIR = "uploads"
PARSERS = {
    ".pdf": PDFParser(),
    ".csv": CSVParser(),
    ".json": JSONParser(),
    ".jsonl": JSONParser(),
}

os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    allowed_roles: Optional[str] = Form(None, description="Comma-separated roles allowed to access this document"),
    current_user: User = Depends(get_current_user),
):
    extension = os.path.splitext(file.filename)[1].lower()
    parser = PARSERS.get(extension)
    if parser is None:
        raise HTTPException(400, f"Unsupported file type '{extension}'. Supported: {sorted(PARSERS)}")

    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as f:
        f.write(await file.read())

    doc_id = str(uuid.uuid4())
    parsed_document = parser.parse(file_path, doc_id=doc_id, filename=file.filename)

    roles = [role.strip() for role in allowed_roles.split(",")] if allowed_roles else [current_user.role]
    chunks = ingest_parsed_document(parsed_document, roles)

    if not chunks:
        raise HTTPException(422, "No extractable content found in document, even with OCR fallback.")

    ocr_pages = sum(1 for page in parsed_document.pages if page.extraction_method == "ocr")

    return {
        "doc_id": doc_id,
        "filename": file.filename,
        "source_type": parsed_document.source_type,
        "pages": len(parsed_document.pages),
        "ocr_pages": ocr_pages,
        "chunks_stored": len(chunks),
        "allowed_roles": roles,
        "embedding_model": EMBEDDING_MODEL_NAME,
        "message": "Document parsed, chunked, embedded, and indexed.",
    }
