from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class ErrorLogStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, source: str, message: str, *, context: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "message": message,
            "context": context or {},
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=True) + "\n")
        return payload

    def list_recent(self, limit: int = 100) -> dict[str, Any]:
        safe_limit = max(1, min(int(limit or 100), 500))
        records = self._read_records()
        recent = list(reversed(records[-safe_limit:]))
        return {
            "items": recent,
            "total": len(records),
            "limit": safe_limit,
            "path": str(self.path),
        }

    def clear(self, *, older_than_days: int | None = None) -> dict[str, Any]:
        records = self._read_records()
        if older_than_days is None:
            if self.path.exists():
                self.path.write_text("", encoding="utf-8")
            return {"ok": True, "removed": len(records), "kept": 0, "total": 0}

        cutoff = datetime.now(timezone.utc) - timedelta(days=max(0, int(older_than_days)))
        kept = [record for record in records if self._parse_timestamp(record.get("timestamp")) >= cutoff]
        removed = len(records) - len(kept)
        with self.path.open("w", encoding="utf-8") as handle:
            for record in kept:
                handle.write(json.dumps(record, ensure_ascii=True) + "\n")
        return {"ok": True, "removed": removed, "kept": len(kept), "total": len(kept)}

    def _read_records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        records: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                raw = line.strip()
                if not raw:
                    continue
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    payload = {
                        "timestamp": "",
                        "source": "error_log",
                        "message": f"Linha invalida no historico de erros: {line_number}",
                        "context": {"raw": raw[:500]},
                    }
                if not isinstance(payload, dict):
                    continue
                payload.setdefault("timestamp", "")
                payload.setdefault("source", "unknown")
                payload.setdefault("message", "")
                payload.setdefault("context", {})
                payload["id"] = f"{payload.get('timestamp', '')}-{line_number}"
                records.append(payload)
        return records

    def _parse_timestamp(self, value: object) -> datetime:
        raw = str(value or "").strip()
        if not raw:
            return datetime.min.replace(tzinfo=timezone.utc)
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
