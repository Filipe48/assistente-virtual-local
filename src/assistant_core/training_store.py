from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from assistant_core.types import OrchestratorAction
from assistant_core.utils import normalize_text


TRAINING_STATUSES = {"draft", "curated", "rejected"}
TRAINING_ACTIONS = {"direct_answer", "gather_evidence", "ask_clarification", "refuse"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_status(status: str) -> str:
    normalized = str(status or "curated").strip().lower()
    return normalized if normalized in TRAINING_STATUSES else "curated"


def _clean_string_list(values: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    cleaned: list[str] = []
    for value in values or []:
        item = str(value or "").strip()
        if item and item not in cleaned:
            cleaned.append(item)
    return cleaned


@dataclass(slots=True)
class TrainingExampleRecord:
    id: str
    query: str
    normalized_query: str
    ideal_answer: str
    expected_action: OrchestratorAction
    expected_plugins: list[str]
    expected_flags: list[str]
    style_tags: list[str]
    risk_tags: list[str]
    quality_tags: list[str]
    status: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "query": self.query,
            "normalized_query": self.normalized_query,
            "ideal_answer": self.ideal_answer,
            "expected_action": self.expected_action,
            "expected_plugins": list(self.expected_plugins),
            "expected_flags": list(self.expected_flags),
            "style_tags": list(self.style_tags),
            "risk_tags": list(self.risk_tags),
            "quality_tags": list(self.quality_tags),
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_list_item(self) -> dict[str, Any]:
        preview = self.ideal_answer.strip().replace("\n", " ")
        if len(preview) > 180:
            preview = preview[:177].rstrip() + "..."
        return {
            "id": self.id,
            "query": self.query,
            "answer_preview": preview,
            "expected_action": self.expected_action,
            "expected_plugins": list(self.expected_plugins),
            "expected_flags": list(self.expected_flags),
            "style_tags": list(self.style_tags),
            "risk_tags": list(self.risk_tags),
            "quality_tags": list(self.quality_tags),
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class TrainingExampleStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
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
                CREATE TABLE IF NOT EXISTS training_examples (
                    id TEXT PRIMARY KEY,
                    query TEXT NOT NULL,
                    normalized_query TEXT NOT NULL,
                    ideal_answer TEXT NOT NULL,
                    expected_action TEXT NOT NULL,
                    expected_plugins_json TEXT NOT NULL,
                    expected_flags_json TEXT NOT NULL,
                    style_tags_json TEXT NOT NULL,
                    risk_tags_json TEXT NOT NULL,
                    quality_tags_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_training_examples_status ON training_examples(status)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_training_examples_normalized_query ON training_examples(normalized_query)"
            )

    def _row_to_record(self, row: sqlite3.Row) -> TrainingExampleRecord:
        action = str(row["expected_action"] or "direct_answer")
        if action not in TRAINING_ACTIONS:
            action = "direct_answer"
        return TrainingExampleRecord(
            id=str(row["id"]),
            query=str(row["query"]),
            normalized_query=str(row["normalized_query"]),
            ideal_answer=str(row["ideal_answer"] or ""),
            expected_action=action,  # type: ignore[assignment]
            expected_plugins=list(json.loads(row["expected_plugins_json"] or "[]")),
            expected_flags=list(json.loads(row["expected_flags_json"] or "[]")),
            style_tags=list(json.loads(row["style_tags_json"] or "[]")),
            risk_tags=list(json.loads(row["risk_tags_json"] or "[]")),
            quality_tags=list(json.loads(row["quality_tags_json"] or "[]")),
            status=_normalize_status(str(row["status"])),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def add_example(
        self,
        *,
        query: str,
        ideal_answer: str = "",
        expected_action: str = "direct_answer",
        expected_plugins: list[str] | None = None,
        expected_flags: list[str] | None = None,
        style_tags: list[str] | None = None,
        risk_tags: list[str] | None = None,
        quality_tags: list[str] | None = None,
        status: str = "curated",
    ) -> TrainingExampleRecord:
        cleaned_query = str(query or "").strip()
        if not cleaned_query:
            raise ValueError("A pergunta do exemplo nao pode ficar vazia.")
        action = str(expected_action or "direct_answer").strip()
        if action not in TRAINING_ACTIONS:
            raise ValueError(f"Acao de treino invalida: {expected_action}")
        now = _now_iso()
        record = TrainingExampleRecord(
            id=uuid.uuid4().hex[:12],
            query=cleaned_query,
            normalized_query=normalize_text(cleaned_query),
            ideal_answer=str(ideal_answer or "").strip(),
            expected_action=action,  # type: ignore[arg-type]
            expected_plugins=_clean_string_list(expected_plugins),
            expected_flags=_clean_string_list(expected_flags),
            style_tags=_clean_string_list(style_tags),
            risk_tags=_clean_string_list(risk_tags),
            quality_tags=_clean_string_list(quality_tags),
            status=_normalize_status(status),
            created_at=now,
            updated_at=now,
        )
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO training_examples (
                    id, query, normalized_query, ideal_answer, expected_action,
                    expected_plugins_json, expected_flags_json, style_tags_json,
                    risk_tags_json, quality_tags_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.query,
                    record.normalized_query,
                    record.ideal_answer,
                    record.expected_action,
                    json.dumps(record.expected_plugins, ensure_ascii=False),
                    json.dumps(record.expected_flags, ensure_ascii=False),
                    json.dumps(record.style_tags, ensure_ascii=False),
                    json.dumps(record.risk_tags, ensure_ascii=False),
                    json.dumps(record.quality_tags, ensure_ascii=False),
                    record.status,
                    record.created_at,
                    record.updated_at,
                ),
            )
        return record

    def list_examples(self, query: str = "", status: str = "") -> list[TrainingExampleRecord]:
        normalized_query = normalize_text(query)
        normalized_status = str(status or "").strip().lower()
        clauses: list[str] = []
        params: list[Any] = []
        if normalized_query:
            clauses.append("(normalized_query LIKE ? OR lower(query) LIKE ?)")
            pattern = f"%{normalized_query}%"
            params.extend([pattern, pattern])
        if normalized_status:
            clauses.append("status = ?")
            params.append(_normalize_status(normalized_status))

        sql = "SELECT * FROM training_examples"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY updated_at DESC, created_at DESC"

        with self._connection() as conn:
            return [self._row_to_record(row) for row in conn.execute(sql, tuple(params)).fetchall()]

    def get_training_examples(self, *, curated_only: bool = True) -> list[TrainingExampleRecord]:
        return self.list_examples(status="curated" if curated_only else "")

    def delete_example(self, example_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM training_examples WHERE id = ?", (example_id,))
            return cursor.rowcount > 0

    def count_by_status(self) -> dict[str, int]:
        counts = {status: 0 for status in sorted(TRAINING_STATUSES)}
        with self._connection() as conn:
            rows = conn.execute("SELECT status, COUNT(*) AS total FROM training_examples GROUP BY status").fetchall()
            for row in rows:
                status = _normalize_status(str(row["status"]))
                counts[status] = int(row["total"] or 0)
        counts["total"] = sum(counts.values())
        return counts

    def export_jsonl(self, destination: Path, *, curated_only: bool = True) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        records = self.get_training_examples(curated_only=curated_only)
        with destination.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
        return destination
