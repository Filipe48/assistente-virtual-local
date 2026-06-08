from __future__ import annotations

import os
from pathlib import Path

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import keyword_terms, normalize_text


EXCLUDED_DIRS = {".venv", "venv", "legacy_snapshot", "runtime", "models", "__pycache__", "musicas_salvas"}


class WorkspaceFilesPlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="workspace_files",
        display_name="Arquivos do Workspace",
        capabilities=["file_search", "file_read"],
        enabled_by_default=True,
        safety_level="medium",
        kind="local",
    )

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        return any(
            term in normalized
            for term in (
                "arquivo",
                "arquivos",
                "pasta",
                "codigo",
                "file",
                ".py",
                ".json",
                ".md",
                "workspace",
                "projeto",
                "configuracao",
                "configuração",
                "modelo",
            )
        )

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        return [PluginTask(id="workspace-1", plugin_id=self.descriptor.id, query=text.strip(), cache_ttl_s=600)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        workspace_root = context.settings.workspace_root
        query = task.query.strip()
        explicit_path = self._extract_explicit_path(query, workspace_root)
        if explicit_path is not None and explicit_path.exists() and explicit_path.is_file():
            content = explicit_path.read_text(encoding="utf-8", errors="ignore")[:4000]
            return PluginResult(
                plugin_id=self.descriptor.id,
                ok=True,
                summary=f"Arquivo encontrado: {explicit_path.name}",
                data={"matches": [{"path": str(explicit_path), "preview": content}]},
                sources=[{"label": explicit_path.name, "url": str(explicit_path), "snippet": content[:240]}],
                persistable=False,
            )

        terms = keyword_terms(query, limit=3)
        matches: list[dict[str, str]] = []
        for current_root, dirnames, filenames in os.walk(workspace_root):
            dirnames[:] = [dirname for dirname in dirnames if dirname not in EXCLUDED_DIRS]
            for filename in filenames:
                lowered = filename.lower()
                if terms and not all(term in lowered or term in current_root.lower() for term in terms):
                    continue
                path = Path(current_root) / filename
                preview = ""
                if path.suffix.lower() in {".py", ".json", ".txt", ".md", ".yaml", ".yml", ".ps1", ".cmd"}:
                    try:
                        preview = path.read_text(encoding="utf-8", errors="ignore")[:500]
                    except Exception:
                        preview = ""
                matches.append({"path": str(path), "preview": preview})
                if len(matches) >= 5:
                    break
            if len(matches) >= 5:
                break

        if not matches:
            return PluginResult(plugin_id=self.descriptor.id, ok=False, summary="Nenhum arquivo relevante encontrado.", errors=["no_match"])
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=f"{len(matches)} arquivos encontrados no workspace.",
            data={"matches": matches},
            sources=[{"label": Path(item["path"]).name, "url": item["path"], "snippet": item["preview"][:240]} for item in matches],
            persistable=False,
        )

    def _extract_explicit_path(self, text: str, workspace_root: Path) -> Path | None:
        for token in text.replace('"', " ").replace("'", " ").split():
            if any(char in token for char in ("/", "\\")) or "." in token:
                candidate = Path(token)
                if not candidate.is_absolute():
                    candidate = (workspace_root / candidate).resolve()
                try:
                    candidate.relative_to(workspace_root)
                except Exception:
                    continue
                return candidate
        return None
