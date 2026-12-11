import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

DEFAULT_DB = Path(__file__).with_name("runtime") / "reviews.sqlite3"


def run_review(action, review_id="", reviewer="", text="", evidence=None):
    path = Path(os.environ.get("TRANSACTION_REVIEW_DB", DEFAULT_DB))
    path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id TEXT PRIMARY KEY,
                draft TEXT NOT NULL,
                evidence TEXT NOT NULL,
                approved_text TEXT,
                reviewer TEXT,
                approved_at TEXT
            )
        """)

        if action == "draft":
            review_id = uuid4().hex
            db.execute(
                "INSERT INTO reviews (id, draft, evidence) VALUES (?, ?, ?)",
                (review_id, text, json.dumps(evidence, ensure_ascii=False)),
            )
            return f"DRAFT — Awaiting officer approval\nReview ID: {review_id}\n\n{text}"

        row = db.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        if row is None:
            raise ValueError(f"No review found for {review_id}.")

        if action == "inspect":
            status = f"Approved by {row['reviewer']} at {row['approved_at']} UTC" if row["approved_at"] else "Awaiting officer approval"
            result = f"{status}\n\nOriginal draft\n{row['draft']}"
            if row["approved_at"]:
                result += f"\n\nApproved wording\n{row['approved_text']}"
            return result + "\n\nEvidence snapshot\n" + json.dumps(
                json.loads(row["evidence"]), indent=2, ensure_ascii=False,
            )

        if action == "approve":
            if not reviewer.strip():
                raise ValueError("Enter an officer name or ID.")
            approved_text = text.strip() or row["draft"]
            changed = db.execute("""
                UPDATE reviews
                SET approved_text = ?, reviewer = ?, approved_at = CURRENT_TIMESTAMP
                WHERE id = ? AND approved_at IS NULL
            """, (approved_text, reviewer.strip(), review_id)).rowcount
            if changed != 1:
                raise ValueError("This review has already been approved. Create a new draft to revise it.")
            return f"Review {review_id} approved by {reviewer.strip()}."

        if action == "show-approved":
            if not row["approved_at"]:
                raise ValueError("Officer approval is required before sharing.")
            return row["approved_text"]

        raise ValueError(f"Unknown action: {action}.")
