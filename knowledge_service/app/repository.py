import json
import os
import sqlite3
from pathlib import Path

from .knowledge_base import DEFAULT_RULES

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE = DATA_DIR / "knowledge.db"


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS rules (
                rule_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                group_name TEXT NOT NULL,
                condition_json TEXT NOT NULL,
                conclusion_json TEXT NOT NULL,
                cf REAL NOT NULL,
                priority INTEGER NOT NULL,
                explanation TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        count = connection.execute("SELECT COUNT(*) FROM rules").fetchone()[0]
        if count == 0:
            for rule in DEFAULT_RULES:
                _insert(connection, rule)


def _insert(connection: sqlite3.Connection, rule: dict) -> None:
    connection.execute(
        """
        INSERT INTO rules (rule_id, name, group_name, condition_json, conclusion_json, cf, priority, explanation, enabled)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rule["rule_id"], rule["name"], rule["group_name"], json.dumps(rule["condition"], ensure_ascii=False),
            json.dumps(rule["conclusion"], ensure_ascii=False), rule["cf"], rule["priority"], rule["explanation"], int(rule["enabled"]),
        ),
    )


def _serialize(row: sqlite3.Row) -> dict:
    return {
        "rule_id": row["rule_id"], "name": row["name"], "group_name": row["group_name"],
        "condition": json.loads(row["condition_json"]), "conclusion": json.loads(row["conclusion_json"]),
        "cf": row["cf"], "priority": row["priority"], "explanation": row["explanation"], "enabled": bool(row["enabled"]),
    }


def list_rules(enabled_only: bool = False) -> list[dict]:
    query = "SELECT * FROM rules"
    if enabled_only:
        query += " WHERE enabled = 1"
    query += " ORDER BY priority, rule_id"
    with _connect() as connection:
        return [_serialize(row) for row in connection.execute(query).fetchall()]


def get_rule(rule_id: str) -> dict | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
    return _serialize(row) if row else None


def create_rule(rule: dict) -> dict:
    with _connect() as connection:
        _insert(connection, rule)
    return get_rule(rule["rule_id"])


def update_rule(rule_id: str, fields: dict) -> dict | None:
    current = get_rule(rule_id)
    if not current:
        return None
    current.update({key: value for key, value in fields.items() if value is not None})
    with _connect() as connection:
        connection.execute(
            """
            UPDATE rules SET name=?, condition_json=?, conclusion_json=?, cf=?, priority=?, explanation=?, enabled=?
            WHERE rule_id=?
            """,
            (current["name"], json.dumps(current["condition"], ensure_ascii=False), json.dumps(current["conclusion"], ensure_ascii=False),
             current["cf"], current["priority"], current["explanation"], int(current["enabled"]), rule_id),
        )
    return get_rule(rule_id)

