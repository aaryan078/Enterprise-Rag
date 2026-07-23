"""
One-off manual smoke test for the ingestion + retrieval pipeline. Not part of the app;
generates a synthetic PDF (real text page + a scanned/image-only page) and runs it end to end:
parse -> chunk -> embed -> store in Qdrant -> BM25 index -> hybrid search -> rerank.
Run with: .venv/Scripts/python.exe _smoke_test.py
"""
import shutil
import sys
import uuid
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))

TEST_DIR = Path(__file__).parent / "_smoke_test_data"


def build_test_pdf(path: Path) -> None:
    doc = fitz.open()

    # Page 1: heading + body text (real text layer)
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Quarterly Security Report", fontsize=20)
    page1.insert_text(
        (72, 110),
        "The enterprise RAG system enforces role-based access control across all document silos.\n"
        "Only authorized departments may query compliance records or audit trails.",
        fontsize=11,
    )

    # Page 2: another real-text page with different content, for retrieval contrast
    page2 = doc.new_page()
    page2.insert_text((72, 72), "Operational Metrics", fontsize=20)
    page2.insert_text(
        (72, 110),
        "Average query latency was 340ms in Q3. The vector database handled 12,000 requests per day.",
        fontsize=11,
    )

    # Page 3: image-only page (renders text into a PNG, embeds as image, no text layer) -> OCR fallback path
    image = Image.new("L", (600, 200), color=255)
    draw = ImageDraw.Draw(image)
    draw.text((20, 80), "Scanned page: employee access audit log 2026", fill=0)
    image_path = TEST_DIR / "scan.png"
    image.save(image_path)

    page3 = doc.new_page()
    page3.insert_image(fitz.Rect(72, 72, 672, 272), filename=str(image_path))

    doc.save(path)
    doc.close()


def main():
    TEST_DIR.mkdir(exist_ok=True)
    pdf_path = TEST_DIR / "test_doc.pdf"
    build_test_pdf(pdf_path)
    print(f"[1/6] Built synthetic PDF at {pdf_path}")

    from app.ingestion.parsers.pdf_parser import PDFParser

    parser = PDFParser()
    doc_id = str(uuid.uuid4())
    parsed = parser.parse(str(pdf_path), doc_id=doc_id, filename="test_doc.pdf")
    print(f"[2/6] Parsed {len(parsed.pages)} pages:")
    for page in parsed.pages:
        print(
            f"    page {page.page_number}: method={page.extraction_method} "
            f"chars={page.char_count} headings={page.headings}"
        )
    assert len(parsed.pages) == 3
    assert parsed.pages[0].extraction_method == "text"
    assert parsed.pages[2].extraction_method in ("ocr", "text")  # "text" only if page3 had no image, shouldn't happen

    from app.ingestion.chunker import chunk_document

    chunks = chunk_document(parsed)
    print(f"[3/6] Produced {len(chunks)} chunks. Sample: {chunks[0]}")
    assert chunks, "expected at least one chunk"
    assert all(c["doc_id"] == doc_id for c in chunks)

    from app.services.embedding_service import generate_embeddings, embedding_dimension

    embeddings = generate_embeddings([c["text"] for c in chunks])
    dim = embedding_dimension()
    print(f"[4/6] Generated {len(embeddings)} embeddings of dimension {dim}")
    assert len(embeddings) == len(chunks)
    assert len(embeddings[0]) == dim

    from app.vectorstore.qdrant_db import upsert_chunks
    from app.retrievers.retriever import add_chunks, hybrid_search, keyword_search, semantic_search

    upsert_chunks(chunks, embeddings)
    add_chunks(chunks)
    print("[5/6] Upserted into Qdrant + BM25 index")

    query = "What access controls exist for audit trails?"
    sem = semantic_search(query, limit=5)
    kw = keyword_search(query, limit=5)
    hybrid = hybrid_search(query, limit=3)

    print(f"[6/6] semantic_search -> {len(sem)} hits, keyword_search -> {len(kw)} hits")
    print("Top hybrid results:")
    for item in hybrid:
        print(
            f"    conf={item['confidence']:.3f} via={item['search_types']} "
            f"page={item['metadata'].get('page_number')} text={item['text'][:80]!r}"
        )

    assert hybrid, "expected hybrid_search to return results"
    print("\nPDF PIPELINE SMOKE TEST PASSED")


def test_multi_source_parsers():
    from app.ingestion.chunker import chunk_document
    from app.ingestion.parsers.csv_parser import CSVParser
    from app.ingestion.parsers.json_parser import JSONParser
    from app.ingestion.parsers.sql_connector import SQLConnector

    csv_path = TEST_DIR / "employees.csv"
    csv_path.write_text(
        "id,name,department,salary\n1,Alice,HR,90000\n2,Bob,Engineering,120000\n3,Carol,Finance,110000\n",
        encoding="utf-8",
    )
    csv_doc = CSVParser().parse(str(csv_path), doc_id=str(uuid.uuid4()), filename="employees.csv")
    csv_chunks = chunk_document(csv_doc)
    print(f"[csv] {len(csv_doc.pages)} page(s), {len(csv_chunks)} chunk(s): {csv_chunks[0]['text'][:80]!r}")
    assert csv_chunks
    assert "Alice" in csv_chunks[0]["text"]

    json_path = TEST_DIR / "audit.jsonl"
    json_path.write_text(
        '{"timestamp": "2026-07-01T10:00:00Z", "user": "alice", "action": "login", "status": "success"}\n'
        '{"timestamp": "2026-07-01T10:05:00Z", "user": "bob", "action": "delete_record", "status": "denied"}\n',
        encoding="utf-8",
    )
    json_doc = JSONParser().parse(str(json_path), doc_id=str(uuid.uuid4()), filename="audit.jsonl")
    json_chunks = chunk_document(json_doc)
    print(f"[json] {len(json_doc.pages)} page(s), {len(json_chunks)} chunk(s): {json_chunks[0]['text'][:80]!r}")
    assert json_chunks
    assert "denied" in json_chunks[0]["text"]

    sqlite_path = TEST_DIR / "test.db"
    import sqlite3

    conn = sqlite3.connect(sqlite_path)
    conn.execute("CREATE TABLE compliance_records (id INTEGER, note TEXT)")
    conn.execute("INSERT INTO compliance_records VALUES (1, 'SOC2 audit passed Q2 2026')")
    conn.commit()
    conn.close()

    sql_doc = SQLConnector().parse(
        connection_string=f"sqlite:///{sqlite_path}",
        table_name="compliance_records",
        doc_id=str(uuid.uuid4()),
    )
    sql_chunks = chunk_document(sql_doc)
    print(f"[sql] {len(sql_doc.pages)} page(s), {len(sql_chunks)} chunk(s): {sql_chunks[0]['text'][:80]!r}")
    assert sql_chunks
    assert "SOC2" in sql_chunks[0]["text"]

    print("\nMULTI-SOURCE PARSER SMOKE TEST PASSED")


if __name__ == "__main__":
    try:
        main()
        test_multi_source_parsers()
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)
