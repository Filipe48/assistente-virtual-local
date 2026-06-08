from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(value: str) -> datetime:
    normalized = str(value or "").strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    return datetime.fromisoformat(normalized)


@dataclass(slots=True)
class StableAnswerRecord:
    id: str
    normalized_query: str
    display_query: str
    answer_text: str
    sources: list[dict[str, str]]
    plugin_ids: list[str]
    decision: dict[str, Any]
    created_at: str
    updated_at: str
    last_used_at: str
    use_count: int
    status: str
    last_refresh_error: str

    def to_list_item(self) -> dict[str, Any]:
        preview = self.answer_text.strip().replace("\n", " ")
        if len(preview) > 220:
            preview = preview[:217].rstrip() + "..."
        return {
            "id": self.id,
            "display_query": self.display_query,
            "answer_preview": preview,
            "updated_at": self.updated_at,
            "last_used_at": self.last_used_at,
            "use_count": int(self.use_count),
            "status": self.status,
            "source_count": len(self.sources),
            "cache_origin": "stable_store",
            "last_refresh_error": self.last_refresh_error,
        }


class StableAnswerStore:
    def __init__(self, db_path: Path, *, stale_after_days: int = 30) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.stale_after_days = max(1, int(stale_after_days))
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _ensure_schema(self) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stable_answers (
                    id TEXT PRIMARY KEY,
                    normalized_query TEXT NOT NULL UNIQUE,
                    display_query TEXT NOT NULL,
                    answer_text TEXT NOT NULL,
                    sources_json TEXT NOT NULL,
                    plugin_ids_json TEXT NOT NULL,
                    decision_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_used_at TEXT NOT NULL,
                    use_count INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    last_refresh_error TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_stable_answers_updated_at ON stable_answers(updated_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_stable_answers_last_used_at ON stable_answers(last_used_at DESC)"
            )

    def _desired_status(self, updated_at: str) -> str:
        updated_dt = _parse_iso(updated_at)
        threshold = datetime.now(timezone.utc) - timedelta(days=self.stale_after_days)
        return "desatualizada" if updated_dt < threshold else "salva"

    def _row_to_record(self, row: sqlite3.Row) -> StableAnswerRecord:
        return StableAnswerRecord(
            id=str(row["id"]),
            normalized_query=str(row["normalized_query"]),
            display_query=str(row["display_query"]),
            answer_text=str(row["answer_text"]),
            sources=list(json.loads(row["sources_json"] or "[]")),
            plugin_ids=list(json.loads(row["plugin_ids_json"] or "[]")),
            decision=dict(json.loads(row["decision_json"] or "{}")),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            last_used_at=str(row["last_used_at"]),
            use_count=int(row["use_count"] or 0),
            status=str(row["status"] or "salva"),
            last_refresh_error=str(row["last_refresh_error"] or ""),
        )

    def _sync_status(self, conn: sqlite3.Connection, record: StableAnswerRecord) -> StableAnswerRecord:
        desired_status = self._desired_status(record.updated_at)
        if desired_status == record.status:
            return record
        conn.execute(
            "UPDATE stable_answers SET status = ? WHERE id = ?",
            (desired_status, record.id),
        )
        record.status = desired_status
        return record

    def get_by_normalized_query(self, normalized_query: str, *, touch: bool = True) -> StableAnswerRecord | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM stable_answers WHERE normalized_query = ?",
                (normalized_query,),
            ).fetchone()
            if row is None:
                return None
            record = self._sync_status(conn, self._row_to_record(row))
            if touch:
                record.use_count += 1
                record.last_used_at = _now_iso()
                conn.execute(
                    "UPDATE stable_answers SET last_used_at = ?, use_count = ? WHERE id = ?",
                    (record.last_used_at, record.use_count, record.id),
                )
            return record

    def get_by_id(self, entry_id: str) -> StableAnswerRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM stable_answers WHERE id = ?", (entry_id,)).fetchone()
            if row is None:
                return None
            return self._sync_status(conn, self._row_to_record(row))

    def list_entries(self, query: str = "") -> list[StableAnswerRecord]:
        stripped_query = str(query or "").strip()
        normalized_query = stripped_query.lower()
        sql = "SELECT * FROM stable_answers"
        params: tuple[Any, ...] = ()
        if stripped_query:
            pattern = f"%{normalized_query}%"
            sql += " WHERE lower(display_query) LIKE ? OR normalized_query LIKE ?"
            params = (pattern, pattern)
        sql += " ORDER BY last_used_at DESC, updated_at DESC"

        with self._connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._sync_status(conn, self._row_to_record(row)) for row in rows]

    def upsert_entry(
        self,
        *,
        normalized_query: str,
        display_query: str,
        answer_text: str,
        sources: list[dict[str, str]],
        plugin_ids: list[str],
        decision: dict[str, Any],
        last_refresh_error: str = "",
        increment_use_count: int = 1,
    ) -> StableAnswerRecord:
        now = _now_iso()
        with self._connection() as conn:
            existing = conn.execute(
                "SELECT id, created_at, use_count FROM stable_answers WHERE normalized_query = ?",
                (normalized_query,),
            ).fetchone()
            if existing is None:
                record = StableAnswerRecord(
                    id=uuid.uuid4().hex[:12],
                    normalized_query=normalized_query,
                    display_query=display_query,
                    answer_text=answer_text,
                    sources=list(sources),
                    plugin_ids=list(plugin_ids),
                    decision=dict(decision),
                    created_at=now,
                    updated_at=now,
                    last_used_at=now,
                    use_count=max(1, int(increment_use_count)),
                    status="salva",
                    last_refresh_error=last_refresh_error,
                )
                conn.execute(
                    """
                    INSERT INTO stable_answers (
                        id, normalized_query, display_query, answer_text, sources_json,
                        plugin_ids_json, decision_json, created_at, updated_at,
                        last_used_at, use_count, status, last_refresh_error
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.id,
                        record.normalized_query,
                        record.display_query,
                        record.answer_text,
                        json.dumps(record.sources, ensure_ascii=False),
                        json.dumps(record.plugin_ids, ensure_ascii=False),
                        json.dumps(record.decision, ensure_ascii=False),
                        record.created_at,
                        record.updated_at,
                        record.last_used_at,
                        record.use_count,
                        record.status,
                        record.last_refresh_error,
                    ),
                )
                return record

            record = StableAnswerRecord(
                id=str(existing["id"]),
                normalized_query=normalized_query,
                display_query=display_query,
                answer_text=answer_text,
                sources=list(sources),
                plugin_ids=list(plugin_ids),
                decision=dict(decision),
                created_at=str(existing["created_at"]),
                updated_at=now,
                last_used_at=now,
                use_count=int(existing["use_count"] or 0) + max(1, int(increment_use_count)),
                status="salva",
                last_refresh_error=last_refresh_error,
            )
            conn.execute(
                """
                UPDATE stable_answers
                SET display_query = ?,
                    answer_text = ?,
                    sources_json = ?,
                    plugin_ids_json = ?,
                    decision_json = ?,
                    updated_at = ?,
                    last_used_at = ?,
                    use_count = ?,
                    status = ?,
                    last_refresh_error = ?
                WHERE id = ?
                """,
                (
                    record.display_query,
                    record.answer_text,
                    json.dumps(record.sources, ensure_ascii=False),
                    json.dumps(record.plugin_ids, ensure_ascii=False),
                    json.dumps(record.decision, ensure_ascii=False),
                    record.updated_at,
                    record.last_used_at,
                    record.use_count,
                    record.status,
                    record.last_refresh_error,
                    record.id,
                ),
            )
            return record

    def record_refresh_failure(self, entry_id: str, error_message: str) -> StableAnswerRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM stable_answers WHERE id = ?", (entry_id,)).fetchone()
            if row is None:
                return None
            record = self._row_to_record(row)
            record.last_used_at = _now_iso()
            record.use_count += 1
            record.last_refresh_error = str(error_message or "")
            conn.execute(
                """
                UPDATE stable_answers
                SET last_used_at = ?, use_count = ?, last_refresh_error = ?
                WHERE id = ?
                """,
                (record.last_used_at, record.use_count, record.last_refresh_error, record.id),
            )
            return self._sync_status(conn, record)

    def delete_entry(self, entry_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM stable_answers WHERE id = ?", (entry_id,))
            return cursor.rowcount > 0
