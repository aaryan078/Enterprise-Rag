import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

_lock = threading.Lock()
AUDIT_LOG_PATH = Path(__file__).resolve().parents[1] / "audit_log.jsonl"


def log_query(username: str, role: str, query: str, retrieved_chunks: List[Dict[str, Any]]) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "username": username,
        "role": role,
        "query": query,
        "retrieved": [
            {
                "chunk_id": chunk.get("chunk_id"),
                "doc_id": chunk.get("metadata", {}).get("doc_id"),
                "filename": chunk.get("metadata", {}).get("filename"),
                "confidence": chunk.get("confidence"),
            }
            for chunk in retrieved_chunks
        ],
    }
    with _lock, AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
