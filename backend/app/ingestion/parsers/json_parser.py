import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.ingestion.parsers.base import PageFeatures, ParsedDocument

ENTRIES_PER_BATCH = 20


class JSONParser:
    """Handles both a JSON array/object file (.json) and newline-delimited JSON logs (.jsonl)."""

    def parse(self, file_path: str, doc_id: str, filename: Optional[str] = None) -> ParsedDocument:
        path = Path(file_path)
        entries = self._load_entries(path)

        pages: List[PageFeatures] = []
        for batch_index, start in enumerate(range(0, len(entries), ENTRIES_PER_BATCH), start=1):
            batch = entries[start : start + ENTRIES_PER_BATCH]
            text = "\n\n".join(self._serialize_entry(entry) for entry in batch)
            pages.append(
                PageFeatures(
                    page_number=batch_index,
                    text=text,
                    extraction_method="structured",
                    headings=[f"Entries {start + 1}-{start + len(batch)}"],
                    char_count=len(text),
                )
            )

        if not pages:
            pages = [PageFeatures(page_number=1, text="", extraction_method="structured")]

        return ParsedDocument(
            doc_id=doc_id,
            filename=filename or path.name,
            source_type="json",
            pages=pages,
            metadata={"entry_count": len(entries)},
        )

    def _load_entries(self, path: Path) -> List[Any]:
        if path.suffix.lower() == ".jsonl":
            entries = []
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        entries.append(json.loads(line))
            return entries

        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        return data if isinstance(data, list) else [data]

    def _serialize_entry(self, entry: Any) -> str:
        if isinstance(entry, dict):
            return "\n".join(f"{key}: {value}" for key, value in entry.items())
        return json.dumps(entry)
