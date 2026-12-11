WHENEVER SQLERROR EXIT SQL.SQLCODE

CREATE TABLE IF NOT EXISTS bank_accounts (
    account_id VARCHAR2(20) PRIMARY KEY,
    product VARCHAR2(30) NOT NULL,
    currency VARCHAR2(3) NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_transactions (
    txn_id VARCHAR2(20) PRIMARY KEY,
    account_id VARCHAR2(20) NOT NULL REFERENCES bank_accounts(account_id),
    case_code VARCHAR2(30) NOT NULL,
    description VARCHAR2(120) NOT NULL,
    direction VARCHAR2(6) NOT NULL CHECK (direction IN ('DEBIT', 'CREDIT')),
    amount NUMBER(12,2) NOT NULL CHECK (amount > 0),
    posted_on DATE NOT NULL,
    related_id VARCHAR2(20) REFERENCES bank_transactions(txn_id)
);
CREATE TABLE IF NOT EXISTS bank_events (
    event_id VARCHAR2(20) PRIMARY KEY,
    txn_id VARCHAR2(20) NOT NULL REFERENCES bank_transactions(txn_id),
    event_time TIMESTAMP NOT NULL,
    event_type VARCHAR2(35) NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_policy_chunks (
    chunk_id NUMBER PRIMARY KEY,
    source_name VARCHAR2(255) NOT NULL,
    page_no NUMBER NOT NULL,
    case_code VARCHAR2(30) NOT NULL,
    product VARCHAR2(30) NOT NULL,
    valid_from DATE NOT NULL,
    valid_until DATE NOT NULL,
    chunk_text CLOB NOT NULL,
    embedding VECTOR(1024, FLOAT32) NOT NULL
);
