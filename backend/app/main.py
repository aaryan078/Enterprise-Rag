from fastapi import FastAPI
from app.routes.upload import router as upload_router
from app.routes.chat import router as chat_router
from app.retrievers.retriever import load_persisted_chunks



app = FastAPI(title="Enterprise RAG ")
app.include_router(upload_router)
app.include_router(chat_router)


@app.on_event("startup")
def restore_index():
    load_persisted_chunks()


@app.get("/")
def home():
    return {"message": "Welcome to the Enterprise RAG API!"}