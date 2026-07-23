import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth.dependencies import require_admin
from app.auth.models import User
from app.ingestion.parsers.sql_connector import DEFAULT_ROW_LIMIT, SQLConnector
from app.ingestion.pipeline import ingest_parsed_document

router = APIRouter()
sql_connector = SQLConnector()


class SQLIngestRequest(BaseModel):
    connection_string: str
    table_name: str
    allowed_roles: Optional[List[str]] = None
    row_limit: int = DEFAULT_ROW_LIMIT


@router.post("/ingest/sql")
def ingest_sql_table(request: SQLIngestRequest, current_user: User = Depends(require_admin)):
    # Admin-only: a connection string can point at any reachable database, so this isn't
    # something to expose to arbitrary authenticated users.
    doc_id = str(uuid.uuid4())
    try:
        parsed_document = sql_connector.parse(
            connection_string=request.connection_string,
            table_name=request.table_name,
            doc_id=doc_id,
            row_limit=request.row_limit,
        )
    except Exception as exc:
        raise HTTPException(400, f"Failed to ingest table '{request.table_name}': {exc}")

    roles = request.allowed_roles or [current_user.role]
    chunks = ingest_parsed_document(parsed_document, roles)

    if not chunks:
        raise HTTPException(422, "No rows found to ingest.")

    return {
        "doc_id": doc_id,
        "table": request.table_name,
        "rows_ingested": parsed_document.metadata.get("row_count"),
        "chunks_stored": len(chunks),
        "allowed_roles": roles,
        "message": "Table rows parsed, chunked, embedded, and indexed.",
    }
