from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class PageFeatures:
    """Everything extracted from a single page: body text, detected headings/tables, and how the text was obtained."""

    page_number: int
    text: str
    extraction_method: str  # "text" | "ocr"
    headings: List[str] = field(default_factory=list)
    tables: List[List[List[str]]] = field(default_factory=list)
    char_count: int = 0


@dataclass
class ParsedDocument:
    doc_id: str
    filename: str
    source_type: str
    pages: List[PageFeatures]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def full_text(self) -> str:
        return "\n\n".join(page.text for page in self.pages if page.text)
