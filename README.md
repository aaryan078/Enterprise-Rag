# Enterprise RAG

A secure, context-aware Retrieval-Augmented Generation system for heterogeneous enterprise
data (PDFs, CSV/SQL databases, JSON logs) with strict role-based access control.

## Architecture

```
Documents (PDF / CSV / JSON / SQL)
        |
   Custom parsers (layout-aware headings, tables, OCR fallback)
        |
   Chunker (page-aware, carries citation metadata)
        |
   Local embeddings (BAAI/bge-small-en-v1.5, CPU, no API key needed)
        |
   Qdrant (on-disk, persistent) + BM25 (in-memory)
        |
   Hybrid search (vector + keyword -> reciprocal rank fusion)
        |
   Cross-encoder reranker (ms-marco-MiniLM-L-6-v2)
        |
   RBAC filter (Qdrant payload filter + BM25 filter, admin bypasses)
        |
   Groq LLM (grounded answer + inline citations)
        |
   Audit log (every query: who, what, what was retrieved)
```

**Backend:** FastAPI, SQLAlchemy + SQLite (user/role store), JWT auth, Qdrant (embedded),
sentence-transformers (embeddings + reranker, both local/CPU), Groq (generation).

**Frontend:** React + Vite, React Router, plain CSS.

## Repo layout

```
backend/
  app/
    auth/            JWT auth, user model, bootstrap admin
    ingestion/
      parsers/       PDFParser (OCR + heading/table detection), CSVParser, JSONParser, SQLConnector
      chunker.py      page-aware chunking with citation metadata
      pipeline.py      chunk -> tag RBAC roles -> embed -> store
    retrievers/       hybrid search: BM25 + vector + RRF fusion + rerank
    routes/           /auth, /upload, /chat, /ingest/sql
    services/         embedding_service, reranker_service, llm_service
    vectorstore/      Qdrant client wrapper
  requirements.txt
  _smoke_test.py      manual pipeline smoke test (PDF/CSV/JSON/SQL round trip)
frontend/
  src/
    api/client.js     fetch wrapper for the backend API
    context/          auth context (JWT storage, current user/role)
    pages/            Login, Register, Chat, Upload/Ingest, Admin
    components/       NavBar, ConfidenceMeter, ProtectedRoute
```

## Setup

### Backend

```bash
cd backend
python -m venv .venv
./.venv/Scripts/pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # macOS/Linux

cp .env.example .env
# fill in GROQ_API_KEY and JWT_SECRET_KEY (generate one with:
#   python -c "import secrets; print(secrets.token_hex(32))")

./.venv/Scripts/python -m uvicorn app.main:app --port 8123
```

On first startup, if no users exist yet, a bootstrap admin account is created automatically
(`ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env`, or a random password logged once if you
leave `ADMIN_PASSWORD` blank).

**Optional:** install [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) if you
want scanned/image-only PDF pages to be OCR'd. Without it, those pages are skipped (logged,
not an error).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Defaults to talking to the backend at `http://localhost:8123` (override with
`VITE_API_BASE_URL` in a `.env`, see `.env.example`).

## Environment variables (backend/.env)

| Variable | Purpose | Required |
|---|---|---|
| `GROQ_API_KEY` | LLM generation (Groq) | for `/chat` answers |
| `JWT_SECRET_KEY` | Signs auth tokens | yes, before any real use |
| `JWT_EXPIRE_MINUTES` | Token lifetime | no (default 60) |
| `EMBEDDING_MODEL_NAME` | sentence-transformers model | no (default `BAAI/bge-small-en-v1.5`) |
| `RERANKER_MODEL_NAME` | Cross-encoder model | no (default `ms-marco-MiniLM-L-6-v2`) |
| `QDRANT_URL` | Point at a real Qdrant server instead of embedded/on-disk | no |
| `DATABASE_URL` | User/role store | no (default local SQLite file) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | Bootstrap admin account | no |

None of these are committed — `.env` is gitignored on both frontend and backend; only
`.env.example` (no real values) is tracked.

## RBAC model

- New self-registered users always get the lowest-privilege role (`employee`); only an
  admin can promote a user's role (`PUT /auth/users/{username}/role`).
- Every uploaded document/table is tagged with `allowed_roles` (defaults to the uploader's
  own role). Retrieval filters both the vector search and the keyword search against the
  caller's role; `admin` bypasses the filter and sees everything.
- Every `/chat` query is written to `backend/audit_log.jsonl`: who asked, what they asked,
  and which chunks were returned.

## Data sources supported

| Source | How | Endpoint |
|---|---|---|
| PDF | Custom parser: font-size heading detection, table extraction, OCR fallback | `POST /upload` |
| CSV | Rows grouped into batches, serialized as `column: value` text | `POST /upload` |
| JSON / JSONL | Log entries grouped into batches | `POST /upload` |
| SQL database | Live connection via SQLAlchemy reflection (admin-only) | `POST /ingest/sql` |

## Known limitations

- No query router / intent classifier yet — all sources are searched together in one
  hybrid pass rather than being routed by query type.
- JWT tokens aren't revocable; logout just discards the token client-side.
- CSV/JSON ingestion loads the whole file into memory (fine for demo-sized files).
- SQL connector ingests one table per call, no joins.
- No Docker/deployment setup yet.
