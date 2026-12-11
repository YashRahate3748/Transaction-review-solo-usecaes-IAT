import logging
from datetime import date
from pathlib import Path

import oracledb
from iat_rag_ingestion.components.chunkers.strategies.text.recursive_chunker import RecursiveChunker
from iat_rag_ingestion.components.parsers.strategies.pdf.pdf_parser import PDFParser
from iat_rag_ingestion.config.config_manager import ChunkConfig, ParserConfig
from iat_rag_ingestion.models.document_models import RawDocument

from local import INGESTION, ROOT, embed, settings


def build_chunks():
    parser = PDFParser(ParserConfig(
        contextual_embedding=None,
        parsers_config={"pdf": {"parser_engine": "pdfplumber", "enable_images": False}},
    ))
    chunker = RecursiveChunker(ChunkConfig(
        type="recursive", chunk_size=INGESTION["chunk_size"],
        chunk_overlap=INGESTION["chunk_overlap"],
        embeddings={}, semantic_config={}, separators=["\n\n", "\n", " ", ""],
    ))
    for rule in INGESTION["documents"]:
        name = rule["file"]
        if Path(name).name != name:
            raise ValueError("Policy filenames must be relative to data/policies.")
        path = ROOT / "data" / "policies" / name
        parsed = parser.parse(RawDocument(
            id=name, content=path.read_bytes(), format="pdf",
            metadata={"path": str(path), "file_name": name, "source": "local"},
        ))
        if parsed.metadata.get("error"):
            raise ValueError(f"{name}: {parsed.metadata['error']}")
        count = 0
        for section in parsed.structures:
            if section.structure_type == "text" and section.content.strip():
                for chunk in chunker.chunk_sync(section, document_id=name):
                    count += 1
                    yield (name, section.metadata["page_number"], rule["case"], rule["product"],
                           date.fromisoformat(rule["from"]), date.fromisoformat(rule["until"]), chunk.text)
        if not count:
            raise ValueError(f"No selectable policy text found in {name}.")


def main():
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    rows = [(index, *row, embed(row[-1])) for index, row in enumerate(build_chunks(), 1)]
    if not rows:
        raise ValueError("Register at least one policy PDF in ingestion.yaml.")
    with oracledb.connect(**settings()) as db, db.cursor() as cur:
        cur.execute("DELETE FROM bank_policy_chunks")
        cur.setinputsizes(oracledb.DB_TYPE_NUMBER, 255, oracledb.DB_TYPE_NUMBER, 30, 30,
                          oracledb.DB_TYPE_DATE, oracledb.DB_TYPE_DATE,
                          oracledb.DB_TYPE_CLOB, oracledb.DB_TYPE_VECTOR)
        cur.executemany("INSERT INTO bank_policy_chunks VALUES (:1,:2,:3,:4,:5,:6,:7,:8,:9)", rows)
        db.commit()
    print(f"Indexed {len(rows)} policy chunks in Oracle.")


if __name__ == "__main__":
    main()
