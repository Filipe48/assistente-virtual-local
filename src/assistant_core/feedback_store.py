from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from assistant_core.utils import keyword_terms, normalize_text, tokenize


FEEDBACK_REACTIONS = {"like", "dislike"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_text(value: str | None) -> str:
    return str(value or "").strip()


@dataclass(slots=True)
class ResponseFeedbackRecord:
    id: str
    session_id: str
    turn_id: str
    query_text: str
    normalized_query: str
    answer_text: str
    reaction: str
    note_text: str
    improved_answer_text: str
    created_at: str
    updated_at: str
    last_used_at: str
    use_count: int

    def effective_reference_text(self) -> str:
        corrected = _clean_text(self.improved_answer_text)
        if corrected:
            return corrected
        return _clean_text(self.answer_text)

    def has_corrective_guidance(self) -> bool:
        return self.reaction == "dislike" and bool(_clean_text(self.note_text) or _clean_text(self.improved_answer_text))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "turn_id": self.turn_id,
            "query_text": self.query_text,
            "normalized_query": self.normalized_query,
            "answer_text": self.answer_text,
            "reaction": self.reaction,
            "note_text": self.note_text,
            "improved_answer_text": self.improved_answer_text,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_used_at": self.last_used_at,
            "use_count": self.use_count,
        }

    def to_list_item(self) -> dict[str, Any]:
        preview = self.effective_reference_text().replace("\n", " ").strip()
        if len(preview) > 180:
            preview = preview[:177].rstrip() + "..."
        return {
            "id": self.id,
            "session_id": self.session_id,
            "turn_id": self.turn_id,
            "query_text": self.query_text,
            "reaction": self.reaction,
            "note_text": self.note_text,
            "improved_answer_text": self.improved_answer_text,
            "reference_preview": preview,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "use_count": self.use_count,
        }


class ResponseFeedbackStore:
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
                CREATE TABLE IF NOT EXISTS response_feedback (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL UNIQUE,
                    query_text TEXT NOT NULL,
                    normalized_query TEXT NOT NULL,
                    answer_text TEXT NOT NULL,
                    reaction TEXT NOT NULL,
                    note_text TEXT NOT NULL,
                    improved_answer_text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_used_at TEXT NOT NULL,
                    use_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_response_feedback_query ON response_feedback(normalized_query)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_response_feedback_reaction ON response_feedback(reaction)"
            )

    def _row_to_record(self, row: sqlite3.Row) -> ResponseFeedbackRecord:
        reaction = str(row["reaction"] or "like").strip().lower()
        if reaction not in FEEDBACK_REACTIONS:
            reaction = "like"
        return ResponseFeedbackRecord(
            id=str(row["id"]),
            session_id=str(row["session_id"]),
            turn_id=str(row["turn_id"]),
            query_text=str(row["query_text"]),
            normalized_query=str(row["normalized_query"]),
            answer_text=str(row["answer_text"] or ""),
            reaction=reaction,
            note_text=str(row["note_text"] or ""),
            improved_answer_text=str(row["improved_answer_text"] or ""),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            last_used_at=str(row["last_used_at"]),
            use_count=int(row["use_count"] or 0),
        )

    def save_feedback(
        self,
        *,
        session_id: str,
        turn_id: str,
        query_text: str,
        answer_text: str,
        reaction: str,
        note_text: str = "",
        improved_answer_text: str = "",
    ) -> ResponseFeedbackRecord:
        cleaned_query = _clean_text(query_text)
        cleaned_answer = _clean_text(answer_text)
        normalized_query = normalize_text(cleaned_query)
        normalized_reaction = _clean_text(reaction).lower()
        if not cleaned_query or not cleaned_answer:
            raise ValueError("Feedback precisa de pergunta e resposta associadas.")
        if normalized_reaction not in FEEDBACK_REACTIONS:
            raise ValueError(f"Reacao de feedback invalida: {reaction}")

        existing = self.get_by_turn_id(turn_id)
        now = _now_iso()
        record = ResponseFeedbackRecord(
            id=existing.id if existing is not None else uuid.uuid4().hex[:12],
            session_id=_clean_text(session_id),
            turn_id=_clean_text(turn_id),
            query_text=cleaned_query,
            normalized_query=normalized_query,
            answer_text=cleaned_answer,
            reaction=normalized_reaction,
            note_text=_clean_text(note_text),
            improved_answer_text=_clean_text(improved_answer_text),
            created_at=existing.created_at if existing is not None else now,
            updated_at=now,
            last_used_at=existing.last_used_at if existing is not None else now,
            use_count=existing.use_count if existing is not None else 0,
        )
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO response_feedback (
                    id, session_id, turn_id, query_text, normalized_query, answer_text,
                    reaction, note_text, improved_answer_text, created_at, updated_at,
                    last_used_at, use_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(turn_id) DO UPDATE SET
                    session_id = excluded.session_id,
                    query_text = excluded.query_text,
                    normalized_query = excluded.normalized_query,
                    answer_text = excluded.answer_text,
                    reaction = excluded.reaction,
                    note_text = excluded.note_text,
                    improved_answer_text = excluded.improved_answer_text,
                    updated_at = excluded.updated_at
                """,
                (
                    record.id,
                    record.session_id,
                    record.turn_id,
                    record.query_text,
                    record.normalized_query,
                    record.answer_text,
                    record.reaction,
                    record.note_text,
                    record.improved_answer_text,
                    record.created_at,
                    record.updated_at,
                    record.last_used_at,
                    record.use_count,
                ),
            )
        refreshed = self.get_by_turn_id(turn_id)
        if refreshed is None:
            raise RuntimeError("Nao foi possivel salvar o feedback.")
        return refreshed

    def get_by_turn_id(self, turn_id: str) -> ResponseFeedbackRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM response_feedback WHERE turn_id = ?", (_clean_text(turn_id),)).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_exact_query_entries(self, query: str) -> list[ResponseFeedbackRecord]:
        normalized_query = normalize_text(query)
        if not normalized_query:
            return []
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM response_feedback
                WHERE normalized_query = ?
                ORDER BY updated_at DESC, created_at DESC
                """,
                (normalized_query,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def find_best_exact_entry(self, query: str) -> ResponseFeedbackRecord | None:
        entries = self.list_exact_query_entries(query)
        if not entries:
            return None

        for entry in entries:
            if entry.reaction == "dislike" and _clean_text(entry.improved_answer_text):
                return entry
        for entry in entries:
            if entry.reaction == "like" and _clean_text(entry.effective_reference_text()):
                return entry
        for entry in entries:
            if entry.reaction == "dislike" and entry.has_corrective_guidance():
                return entry
        return entries[0]

    def list_entries(self, query: str = "", reaction: str = "") -> list[ResponseFeedbackRecord]:
        normalized_query = normalize_text(query)
        normalized_reaction = _clean_text(reaction).lower()
        clauses: list[str] = []
        params: list[Any] = []
        if normalized_query:
            pattern = f"%{normalized_query}%"
            clauses.append("(normalized_query LIKE ? OR lower(query_text) LIKE ?)")
            params.extend([pattern, pattern])
        if normalized_reaction in FEEDBACK_REACTIONS:
            clauses.append("reaction = ?")
            params.append(normalized_reaction)

        sql = "SELECT * FROM response_feedback"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY updated_at DESC, created_at DESC"
        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_record(row) for row in rows]

    def count_by_reaction(self) -> dict[str, int]:
        counts = {"like": 0, "dislike": 0}
        with self._connection() as conn:
            rows = conn.execute("SELECT reaction, COUNT(*) AS total FROM response_feedback GROUP BY reaction").fetchall()
        for row in rows:
            reaction = str(row["reaction"] or "").strip().lower()
            if reaction in counts:
                counts[reaction] = int(row["total"] or 0)
        counts["total"] = counts["like"] + counts["dislike"]
        return counts

    def delete_entry(self, feedback_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM response_feedback WHERE id = ?", (_clean_text(feedback_id),))
            return cursor.rowcount > 0

    def _score_relevance(self, query: str, record: ResponseFeedbackRecord) -> float:
        normalized_query = normalize_text(query)
        if not normalized_query:
            return 0.0
        if record.normalized_query == normalized_query:
            return 10.0

        query_tokens = {token for token in tokenize(query) if len(token) >= 3}
        record_tokens = {token for token in tokenize(record.query_text) if len(token) >= 3}
        if not query_tokens or not record_tokens:
            return 0.0

        overlap = query_tokens & record_tokens
        if not overlap:
            return 0.0

        union = query_tokens | record_tokens
        score = len(overlap) / max(len(union), 1)

        query_terms = set(keyword_terms(query, limit=8))
        record_terms = set(keyword_terms(record.query_text, limit=8))
        if query_terms and record_terms:
            score += 0.3 * (len(query_terms & record_terms) / max(len(query_terms | record_terms), 1))

        if any(any(char.isdigit() for char in token) for token in overlap):
            score += 0.25
        if normalized_query in record.normalized_query or record.normalized_query in normalized_query:
            score += 0.2
        if record.reaction == "dislike" and record.has_corrective_guidance():
            score += 0.05
        if record.reaction == "like":
            score += 0.03
        return score

    def find_relevant_entries(
        self,
        query: str,
        *,
        limit: int = 3,
        corrective_only: bool = False,
        min_score: float = 0.24,
    ) -> list[ResponseFeedbackRecord]:
        candidates = [
            record
            for record in self.list_entries()
            if not corrective_only or record.has_corrective_guidance()
        ]
        scored: list[tuple[float, ResponseFeedbackRecord]] = []
        for record in candidates:
            score = self._score_relevance(query, record)
            if score >= min_score:
                scored.append((score, record))
        scored.sort(key=lambda item: (item[0], item[1].updated_at), reverse=True)
        return [record for _score, record in scored[: max(1, int(limit))]]

    def mark_used(self, feedback_ids: list[str]) -> None:
        cleaned_ids = [_clean_text(item) for item in feedback_ids if _clean_text(item)]
        if not cleaned_ids:
            return
        now = _now_iso()
        with self._connection() as conn:
            conn.executemany(
                """
                UPDATE response_feedback
                SET use_count = use_count + 1,
                    last_used_at = ?
                WHERE id = ?
                """,
                [(now, feedback_id) for feedback_id in cleaned_ids],
            )

    def has_corrective_feedback(self, query: str) -> bool:
        exact = self.find_best_exact_entry(query)
        if exact is not None and exact.has_corrective_guidance():
            return True
        return bool(self.find_relevant_entries(query, limit=1, corrective_only=True, min_score=0.32))

    def export_jsonl(self, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", encoding="utf-8") as handle:
            for record in self.list_entries():
                handle.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
        return destination
