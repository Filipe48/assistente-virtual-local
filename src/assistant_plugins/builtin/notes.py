from __future__ import annotations

from datetime import datetime
from pathlib import Path

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import keyword_terms, normalize_text


class NotesPlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="notes",
        display_name="Notas",
        capabilities=["notes_read", "notes_write"],
        enabled_by_default=True,
        safety_level="low",
        kind="local",
    )

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        return "nota" in normalized or "anot" in normalized

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        normalized = normalize_text(text)
        action = "create" if any(token in normalized for token in ("crie nota", "criar nota", "anote", "salve nota")) else "search"
        return [PluginTask(id="notes-1", plugin_id=self.descriptor.id, query=text.strip(), params={"action": action}, cache_ttl_s=120)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        action = str(task.params.get("action", "search"))
        notes_dir = context.settings.notes_dir
        notes_dir.mkdir(parents=True, exist_ok=True)
        if action == "create":
            body = task.query
            for prefix in ("crie nota", "criar nota", "anote", "salve nota"):
                if body.lower().startswith(prefix):
                    body = body[len(prefix):].strip(" :,-")
                    break
            if not body:
                return PluginResult(plugin_id=self.descriptor.id, ok=False, summary="Nenhum conteudo de nota foi informado.", errors=["empty_note"])
            file_name = f"note_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.txt"
            path = notes_dir / file_name
            path.write_text(body, encoding="utf-8")
            direct_response = f"Nota criada com sucesso em {path.name}.\nConteudo salvo:\n{body}"
            return PluginResult(
                plugin_id=self.descriptor.id,
                ok=True,
                summary=f"Nota criada em {path.name}.",
                data={"created": str(path), "content": body},
                sources=[{"label": path.name, "url": str(path), "snippet": body[:240]}],
                direct_response=direct_response,
                persistable=False,
            )

        terms = keyword_terms(task.query)
        matches: list[dict[str, str]] = []
        for path in sorted(notes_dir.glob("*.txt"), reverse=True):
            content = path.read_text(encoding="utf-8", errors="ignore")
            haystack = f"{path.name.lower()} {content.lower()}"
            if terms and not all(term in haystack for term in terms):
                continue
            matches.append({"path": str(path), "preview": content[:400]})
            if len(matches) >= 5:
                break
        if not matches:
            return PluginResult(plugin_id=self.descriptor.id, ok=False, summary="Nenhuma nota encontrada.", errors=["no_match"])
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=f"{len(matches)} notas encontradas.",
            data={"matches": matches},
            sources=[{"label": Path(item["path"]).name, "url": item["path"], "snippet": item["preview"][:240]} for item in matches],
            persistable=False,
        )
