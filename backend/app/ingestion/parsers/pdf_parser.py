import logging
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional

import fitz  # PyMuPDF

from app.ingestion.parsers.base import PageFeatures, ParsedDocument
from app.ingestion.parsers.ocr import ocr_page

logger = logging.getLogger(__name__)

# Below this many characters of extracted text, a page is assumed to be a scan/image and gets OCR'd instead.
MIN_TEXT_CHARS_PER_PAGE = 20

# A line must be at least this much larger than the page's body font size to be classified as a heading.
HEADING_SIZE_RATIO = 1.15
HEADING_MAX_WORDS = 12


class PDFParser:
    """
    Custom PDF parser (no reliance on a generic `extract_text`):
      - layout-aware heading detection from font-size statistics
      - table extraction via PyMuPDF's table finder
      - OCR fallback for scanned/image-only pages
    """

    def parse(self, file_path: str, doc_id: str, filename: Optional[str] = None) -> ParsedDocument:
        path = Path(file_path)
        document = fitz.open(path)

        try:
            pages: List[PageFeatures] = [
                self._parse_page(document[page_index], page_index + 1) for page_index in range(len(document))
            ]
            metadata = dict(document.metadata or {})
        finally:
            document.close()

        return ParsedDocument(
            doc_id=doc_id,
            filename=filename or path.name,
            source_type="pdf",
            pages=pages,
            metadata=metadata,
        )

    def _parse_page(self, page: "fitz.Page", page_number: int) -> PageFeatures:
        text_dict = page.get_text("dict")
        headings = self._extract_headings(text_dict)
        tables = self._extract_tables(page)

        plain_text = page.get_text("text") or ""
        extraction_method = "text"

        if len(plain_text.strip()) < MIN_TEXT_CHARS_PER_PAGE:
            ocr_text = ocr_page(page)
            if len(ocr_text.strip()) > len(plain_text.strip()):
                plain_text = ocr_text
                extraction_method = "ocr"

        page_text = self._compose_page_text(plain_text, tables)

        return PageFeatures(
            page_number=page_number,
            text=page_text,
            extraction_method=extraction_method,
            headings=headings,
            tables=tables,
            char_count=len(page_text),
        )

    def _extract_headings(self, text_dict: Dict[str, Any]) -> List[str]:
        line_records = []  # (line_text, max_font_size_in_line)
        weighted_sizes: List[float] = []

        for block in text_dict.get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                line_text = "".join(span.get("text", "") for span in spans).strip()
                if not line_text:
                    continue

                max_size = 0.0
                for span in spans:
                    span_text = span.get("text", "")
                    size = span.get("size", 0.0)
                    max_size = max(max_size, size)
                    # Weight by character count so a page's dominant body-text size wins the median,
                    # not whichever span happens to come first.
                    weighted_sizes.extend([size] * len(span_text))

                line_records.append((line_text, max_size))

        if not weighted_sizes:
            return []

        body_size = median(weighted_sizes)
        headings = []
        for line_text, size in line_records:
            word_count = len(line_text.split())
            if size >= body_size * HEADING_SIZE_RATIO and 0 < word_count <= HEADING_MAX_WORDS:
                headings.append(line_text)

        return headings

    def _extract_tables(self, page: "fitz.Page") -> List[List[List[str]]]:
        tables: List[List[List[str]]] = []
        finder = getattr(page, "find_tables", None)
        if finder is None:
            return tables

        try:
            for table in finder().tables:
                tables.append(table.extract())
        except Exception as exc:
            logger.warning("Table extraction failed on page %s: %s", page.number + 1, exc)

        return tables

    def _compose_page_text(self, plain_text: str, tables: List[List[List[str]]]) -> str:
        parts = [plain_text.strip()]
        for table in tables:
            rows = ["\t".join("" if cell is None else str(cell) for cell in row) for row in table]
            if rows:
                parts.append("[TABLE]\n" + "\n".join(rows))
        return "\n\n".join(part for part in parts if part)
