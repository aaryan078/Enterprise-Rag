from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.audit import log_query
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.retrievers.retriever import search_documents
from app.services.llm_service import generate_response

router = APIRouter()


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


@router.post("/chat")
def chat(request: QueryRequest, current_user: User = Depends(get_current_user)):
    retrieved_chunks = search_documents(request.query, limit=request.top_k, role=current_user.role)
    answer = generate_response(request.query, retrieved_chunks)
    log_query(current_user.username, current_user.role, request.query, retrieved_chunks)

    citations = [
        {
            "chunk_id": chunk["chunk_id"],
            "filename": chunk["metadata"].get("filename"),
            "page_number": chunk["metadata"].get("page_number"),
            "heading": chunk["metadata"].get("heading"),
            "extraction_method": chunk["metadata"].get("extraction_method"),
            "confidence": round(chunk.get("confidence", 0.0), 3),
            "retrieved_via": chunk.get("search_types", []),
            "text_preview": chunk["text"][:300],
        }
        for chunk in retrieved_chunks
    ]

    return {
        "query": request.query,
        "answer": answer,
        "citations": citations,
        "retrieval_trace": retrieved_chunks,
    }
