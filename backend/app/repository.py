import json
import sqlite3
from datetime import UTC, datetime

from .config import HISTORY_DB
from .models import ReviewInput


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(HISTORY_DB)
    connection.row_factory = sqlite3.Row
    return connection


def initialize() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                product_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                review_json TEXT NOT NULL,
                analysis_json TEXT NOT NULL
            )
            """
        )


def save(review: ReviewInput, analysis: dict) -> int:
    created_at = datetime.now(UTC).isoformat()
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO analysis_history
                (created_at, product_id, product_name, review_json, analysis_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (created_at, review.product_id, review.product_name, review.model_dump_json(), json.dumps(analysis, ensure_ascii=False)),
        )
        return int(cursor.lastrowid)


def list_by_product(product_id: str) -> list[dict]:
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT id, created_at, review_json, analysis_json
            FROM analysis_history
            WHERE product_id = ?
            ORDER BY id DESC
            """,
            (product_id,),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "created_at": row["created_at"],
            "review": json.loads(row["review_json"]),
            "analysis": json.loads(row["analysis_json"]),
        }
        for row in rows
    ]

