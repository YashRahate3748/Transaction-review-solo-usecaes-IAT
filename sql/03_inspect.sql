SELECT txn_id, account_id, case_code, direction, amount, posted_on, related_id
FROM bank_transactions ORDER BY txn_id;

SELECT event_id, txn_id, event_type, event_time FROM bank_events ORDER BY event_time;

SELECT source_name, page_no, case_code, product, VECTOR_DIMENSION_COUNT(embedding) AS dimensions
FROM bank_policy_chunks ORDER BY chunk_id;
