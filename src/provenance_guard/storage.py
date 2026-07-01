from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Repository:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS submissions (
                    content_id TEXT PRIMARY KEY,
                    creator_id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    attribution TEXT NOT NULL,
                    ai_likelihood REAL NOT NULL,
                    confidence REAL NOT NULL,
                    transparency_label TEXT NOT NULL,
                    signals_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    appeal_reasoning TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    content_id TEXT NOT NULL,
                    creator_id TEXT NOT NULL,
                    attribution TEXT NOT NULL,
                    ai_likelihood REAL NOT NULL,
                    confidence REAL NOT NULL,
                    transparency_label TEXT NOT NULL,
                    signals_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    appeal_reasoning TEXT,
                    FOREIGN KEY(content_id) REFERENCES submissions(content_id)
                );
                """
            )

    @staticmethod
    def _submission_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "content_id": row["content_id"],
            "creator_id": row["creator_id"],
            "text": row["text"],
            "attribution": row["attribution"],
            "ai_likelihood": row["ai_likelihood"],
            "confidence": row["confidence"],
            "transparency_label": row["transparency_label"],
            "signals": json.loads(row["signals_json"]),
            "status": row["status"],
            "appeal_reasoning": row["appeal_reasoning"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _event_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "event_id": row["event_id"],
            "event_type": row["event_type"],
            "timestamp": row["timestamp"],
            "content_id": row["content_id"],
            "creator_id": row["creator_id"],
            "attribution": row["attribution"],
            "ai_likelihood": row["ai_likelihood"],
            "confidence": row["confidence"],
            "transparency_label": row["transparency_label"],
            "signals": json.loads(row["signals_json"]),
            "status": row["status"],
            "appeal_reasoning": row["appeal_reasoning"],
        }

    def create_submission(
        self,
        creator_id: str,
        text: str,
        decision: dict[str, Any],
    ) -> dict[str, Any]:
        content_id = str(uuid.uuid4())
        timestamp = utc_now()
        signals_json = json.dumps(decision["signals"], separators=(",", ":"))
        event_id = str(uuid.uuid4())

        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO submissions (
                    content_id, creator_id, text, attribution, ai_likelihood, confidence,
                    transparency_label, signals_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'classified', ?, ?)
                """,
                (
                    content_id,
                    creator_id,
                    text,
                    decision["attribution"],
                    decision["ai_likelihood"],
                    decision["confidence"],
                    decision["transparency_label"],
                    signals_json,
                    timestamp,
                    timestamp,
                ),
            )
            connection.execute(
                """
                INSERT INTO audit_events (
                    event_id, event_type, timestamp, content_id, creator_id, attribution,
                    ai_likelihood, confidence, transparency_label, signals_json, status
                ) VALUES (?, 'classification', ?, ?, ?, ?, ?, ?, ?, ?, 'classified')
                """,
                (
                    event_id,
                    timestamp,
                    content_id,
                    creator_id,
                    decision["attribution"],
                    decision["ai_likelihood"],
                    decision["confidence"],
                    decision["transparency_label"],
                    signals_json,
                ),
            )
        return self.get_submission(content_id)

    def get_submission(self, content_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM submissions WHERE content_id = ?",
                (content_id,),
            ).fetchone()
        return self._submission_dict(row) if row else None

    def submit_appeal(self, content_id: str, creator_id: str, reasoning: str) -> dict[str, Any]:
        timestamp = utc_now()
        event_id = str(uuid.uuid4())
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM submissions WHERE content_id = ?",
                (content_id,),
            ).fetchone()
            if row is None:
                raise LookupError("content_not_found")
            if row["creator_id"] != creator_id:
                raise PermissionError("creator_mismatch")

            connection.execute(
                """
                UPDATE submissions
                SET status = 'under_review', appeal_reasoning = ?, updated_at = ?
                WHERE content_id = ?
                """,
                (reasoning, timestamp, content_id),
            )
            connection.execute(
                """
                INSERT INTO audit_events (
                    event_id, event_type, timestamp, content_id, creator_id, attribution,
                    ai_likelihood, confidence, transparency_label, signals_json, status,
                    appeal_reasoning
                ) VALUES (?, 'appeal_submitted', ?, ?, ?, ?, ?, ?, ?, ?, 'under_review', ?)
                """,
                (
                    event_id,
                    timestamp,
                    content_id,
                    creator_id,
                    row["attribution"],
                    row["ai_likelihood"],
                    row["confidence"],
                    row["transparency_label"],
                    row["signals_json"],
                    reasoning,
                ),
            )
        result = self.get_submission(content_id)
        if result is None:
            raise RuntimeError("Appealed submission disappeared")
        return result

    def list_audit_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events ORDER BY timestamp DESC, rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._event_dict(row) for row in rows]

    def list_appeals(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM submissions WHERE status = 'under_review' ORDER BY updated_at DESC"
            ).fetchall()
        return [self._submission_dict(row) for row in rows]
