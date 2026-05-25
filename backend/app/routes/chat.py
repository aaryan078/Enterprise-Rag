from fastapi import APIRouter
from pydantic import BaseModel

from app.retrievers.retriever import search_documents
from app.services.llm_service import generate_response

router = APIRouter()


class QueryRequest(BaseModel):
    query: str


@router.post("/chat")
def chat(request: QueryRequest):

    retrieved_chunks = search_documents(request.query)

    answer = generate_response(
        request.query,
        retrieved_chunks
    )

    return {
        "query": request.query,
        "answer": answer,
        "sources": retrieved_chunks
    }