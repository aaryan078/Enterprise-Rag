import csv
from pathlib import Path
from typing import List, Optional

from app.ingestion.parsers.base import PageFeatures, ParsedDocument

ROWS_PER_BATCH = 25


class CSVParser:
    """Groups CSV rows into batches, each becoming one chunk-able unit (mirrors a PDF 'page')."""

    def parse(self, file_path: str, doc_id: str, filename: Optional[str] = None) -> ParsedDocument:
        path = Path(file_path)
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []
            rows = list(reader)

        pages: List[PageFeatures] = []
        for batch_index, start in enumerate(range(0, len(rows), ROWS_PER_BATCH), start=1):
            batch = rows[start : start + ROWS_PER_BATCH]
            text = self._serialize_rows(fieldnames, batch)
            pages.append(
                PageFeatures(
                    page_number=batch_index,
                    text=text,
                    extraction_method="structured",
                    headings=[f"Rows {start + 1}-{start + len(batch)}"],
                    tables=[[fieldnames] + [[row.get(col, "") for col in fieldnames] for row in batch]],
                    char_count=len(text),
                )
            )

        if not pages:
            pages = [PageFeatures(page_number=1, text="", extraction_method="structured")]

        return ParsedDocument(
            doc_id=doc_id,
            filename=filename or path.name,
            source_type="csv",
            pages=pages,
            metadata={"columns": fieldnames, "row_count": len(rows)},
        )

    def _serialize_rows(self, fieldnames: List[str], rows: List[dict]) -> str:
        return "\n".join(", ".join(f"{column}: {row.get(column, '')}" for column in fieldnames) for row in rows)
