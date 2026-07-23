from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.auth.bootstrap import bootstrap_admin
from app.auth.db import init_db
from app.routes.auth import router as auth_router
from app.routes.upload import router as upload_router
from app.routes.chat import router as chat_router
from app.routes.ingest_sql import router as ingest_sql_router
from app.retrievers.retriever import rebuild_index_from_store



app = FastAPI(title="Enterprise RAG ")

# Local dev only: Vite runs on a different origin than the API, and picks whatever port is free.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(ingest_sql_router)


@app.on_event("startup")
def startup():
    init_db()
    bootstrap_admin()
    rebuild_index_from_store()


@app.get("/")
def home():
    return {"message": "Welcome to the Enterprise RAG API!"}