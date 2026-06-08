from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from assistant_core.types import ChatTurn, SessionRecord


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _turn_id() -> str:
    return uuid.uuid4().hex[:12]


class SessionStore:
    def __init__(self, sessions_dir: Path) -> None:
        self.sessions_dir = sessions_dir
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, session_id: str) -> Path:
        return self.sessions_dir / f"{session_id}.json"

    def create(self, title: str = "Nova conversa") -> SessionRecord:
        session_id = uuid.uuid4().hex[:12]
        now = _now_iso()
        record = SessionRecord(id=session_id, title=title, created_at=now, updated_at=now)
        self.save(record)
        return record

    def save(self, record: SessionRecord) -> None:
        payload = {
            "id": record.id,
            "title": record.title,
            "created_at": record.created_at,
            "updated_at": record.updated_at,
            "turns": [asdict(turn) for turn in record.turns],
        }
        self._path_for(record.id).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def get(self, session_id: str) -> SessionRecord | None:
        path = self._path_for(session_id)
        if not path.exists():
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
        turns: list[ChatTurn] = []
        needs_save = False
        for turn in payload.get("turns", []):
            if not isinstance(turn, dict):
                continue
            turn_payload = dict(turn)
            if not turn_payload.get("id"):
                turn_payload["id"] = _turn_id()
                needs_save = True
            if "feedback" not in turn_payload or not isinstance(turn_payload.get("feedback"), dict):
                turn_payload["feedback"] = {}
                needs_save = True
            turns.append(ChatTurn(**turn_payload))
        record = SessionRecord(
            id=payload["id"],
            title=payload.get("title", "Nova conversa"),
            created_at=payload.get("created_at", _now_iso()),
            updated_at=payload.get("updated_at", _now_iso()),
            turns=turns,
        )
        if needs_save:
            self.save(record)
        return record

    def ensure(self, session_id: str | None) -> SessionRecord:
        if session_id:
            existing = self.get(session_id)
            if existing is not None:
                return existing
        return self.create()

    def delete(self, session_id: str) -> bool:
        cleaned_session_id = str(session_id or "").strip()
        if not cleaned_session_id:
            return False
        path = self._path_for(cleaned_session_id)
        if not path.exists():
            return False
        path.unlink()
        return True

    def append_turns(
        self,
        session_id: str,
        *,
        user_text: str,
        assistant_text: str,
        sources: list[dict[str, object]] | None = None,
    ) -> SessionRecord:
        record = self.ensure(session_id)
        now = _now_iso()
        if not record.turns and user_text.strip():
            record.title = user_text.strip()[:60]
        record.turns.append(ChatTurn(id=_turn_id(), role="user", text=user_text, created_at=now))
        record.turns.append(ChatTurn(id=_turn_id(), role="assistant", text=assistant_text, created_at=now, sources=sources or []))
        record.updated_at = now
        self.save(record)
        return record

    def update_turn_feedback(self, session_id: str, turn_id: str, feedback: dict[str, object]) -> SessionRecord | None:
        record = self.get(session_id)
        if record is None:
            return None
        cleaned_turn_id = str(turn_id or "").strip()
        updated = False
        for turn in record.turns:
            if turn.id != cleaned_turn_id:
                continue
            turn.feedback = dict(feedback or {})
            updated = True
            break
        if not updated:
            return None
        record.updated_at = _now_iso()
        self.save(record)
        return record

    def list(self) -> list[SessionRecord]:
        records: list[SessionRecord] = []
        for path in sorted(self.sessions_dir.glob("*.json"), reverse=True):
            record = self.get(path.stem)
            if record is not None:
                records.append(record)
        records.sort(key=lambda item: item.updated_at, reverse=True)
        return records
