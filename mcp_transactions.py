from decimal import Decimal

import oracledb
from mcp.server.fastmcp import FastMCP

from local import settings

mcp = FastMCP("bank-transaction-evidence", log_level="WARNING")


def records(cursor):
    names = [column.name.lower() for column in cursor.description]
    return [
        {key: (str(value) if isinstance(value, Decimal)
               else value.isoformat() if hasattr(value, "isoformat") else value)
         for key, value in zip(names, row)}
        for row in cursor
    ]


@mcp.tool()
def get_transaction(account_id: str, transaction_id: str) -> dict:
    """Look up one account's transaction, linked original, and processing events."""
    with oracledb.connect(**settings()) as db, db.cursor() as cur:
        cur.execute("""
            SELECT t.*, a.product, a.currency FROM bank_transactions t
            JOIN bank_accounts a ON a.account_id = t.account_id
            WHERE t.account_id = :acct AND t.txn_id = :txn
        """, acct=account_id, txn=transaction_id, fetch_decimals=True)
        entries = records(cur)
        if not entries:
            return {"error": "Transaction not found for this account."}
        txn = entries[0]
        cur.execute("""
            SELECT txn_id, amount, direction FROM bank_transactions
            WHERE account_id = :acct AND txn_id = :linked_txn
        """, acct=account_id, linked_txn=txn["related_id"], fetch_decimals=True)
        linked = records(cur)
        cur.execute("""
            SELECT event_id, txn_id, event_time, event_type FROM bank_events
            WHERE txn_id = :txn OR txn_id = :linked_txn
            ORDER BY event_time, event_id
        """, txn=transaction_id, linked_txn=linked[0]["txn_id"] if linked else None)
        return {"transaction": txn, "original": linked[0] if linked else None, "events": records(cur)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
