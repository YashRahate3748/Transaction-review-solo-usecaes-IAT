from asyncio import to_thread
from datetime import datetime

from iat_rag_retrieval.models import RetrievalQueryConfig
from iat_rag_retrieval.retriever import IATRAGRetriever

from local import embed


async def find_policy(db, txn, question):
    hits = await IATRAGRetriever(db=db).fetch_result_single_retrieval(
        RetrievalQueryConfig(
            query="""
                SELECT chunk_id, chunk_text, source_name, page_no,
                       1 - VECTOR_DISTANCE(embedding, :vec, COSINE) AS score
                FROM bank_policy_chunks
                WHERE case_code = :case_code AND product = :prod
                  AND :posted_day BETWEEN valid_from AND valid_until
                ORDER BY score DESC, chunk_id FETCH FIRST 3 ROWS ONLY
            """,
            params={"vec": await to_thread(embed, f"{txn['description']} {question}"),
                    "case_code": txn["case_code"], "prod": txn["product"],
                    "posted_day": datetime.fromisoformat(txn["posted_on"])},
            content_col="CHUNK_TEXT",
            additional_metadata_cols=["SOURCE_NAME", "PAGE_NO"],
        ),
    )
    return [
        {"file": hit.result_metadata["SOURCE_NAME"], "page": int(hit.result_metadata["PAGE_NO"]),
         "text": hit.content}
        for hit in hits
    ]
