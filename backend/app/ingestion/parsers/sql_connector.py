from typing import List, Optional

from sqlalchemy import MetaData, create_engine, select

from app.ingestion.parsers.base import PageFeatures, ParsedDocument

ROWS_PER_BATCH = 25
DEFAULT_ROW_LIMIT = 2000


class SQLConnector:
    """
    Connects to a live SQL database and pulls rows from a single table.
    Uses SQLAlchemy reflection (not string-formatted SQL) so the table name is validated
    against the database's real schema rather than interpolated into a query.
    """

    def parse(
        self,
        connection_string: str,
        table_name: str,
        doc_id: str,
        filename: Optional[str] = None,
        row_limit: int = DEFAULT_ROW_LIMIT,
    ) -> ParsedDocument:
        engine = create_engine(connection_string)
        try:
            metadata = MetaData()
            metadata.reflect(bind=engine, only=[table_name])
            if table_name not in metadata.tables:
                raise ValueError(f"Table '{table_name}' not found in the connected database.")

            table = metadata.tables[table_name]
            columns = [column.name for column in table.columns]

            with engine.connect() as connection:
                result = connection.execute(select(table).limit(row_limit))
                rows = [dict(zip(columns, row)) for row in result.fetchall()]
        finally:
            engine.dispose()

        pages: List[PageFeatures] = []
        for batch_index, start in enumerate(range(0, len(rows), ROWS_PER_BATCH), start=1):
            batch = rows[start : start + ROWS_PER_BATCH]
            text = "\n".join(
                ", ".join(f"{column}: {row.get(column, '')}" for column in columns) for row in batch
            )
            pages.append(
                PageFeatures(
                    page_number=batch_index,
                    text=text,
                    extraction_method="structured",
                    headings=[f"{table_name} rows {start + 1}-{start + len(batch)}"],
                    tables=[[columns] + [[row.get(column, "") for column in columns] for row in batch]],
                    char_count=len(text),
                )
            )

        if not pages:
            pages = [PageFeatures(page_number=1, text="", extraction_method="structured")]

        return ParsedDocument(
            doc_id=doc_id,
            filename=filename or f"{table_name}.sql",
            source_type="sql",
            pages=pages,
            metadata={"table": table_name, "columns": columns, "row_count": len(rows)},
        )
