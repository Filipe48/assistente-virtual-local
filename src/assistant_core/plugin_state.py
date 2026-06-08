from __future__ import annotations

import json
from pathlib import Path


class PluginStateStore:
    def __init__(self, path: Path, defaults: dict[str, bool]) -> None:
        self.path = path
        self.defaults = dict(defaults)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps(self.defaults, ensure_ascii=True, indent=2), encoding="utf-8")

    def load(self) -> dict[str, bool]:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            payload = {}
        merged = dict(self.defaults)
        merged.update({str(k): bool(v) for k, v in payload.items()})
        return merged

    def save(self, state: dict[str, bool]) -> None:
        self.path.write_text(json.dumps(state, ensure_ascii=True, indent=2), encoding="utf-8")

    def set_enabled(self, plugin_id: str, enabled: bool) -> dict[str, bool]:
        state = self.load()
        state[plugin_id] = enabled
        self.save(state)
        return state
