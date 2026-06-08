from __future__ import annotations

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import normalize_text


class DatabasePlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="database",
        display_name="Banco de Dados",
        capabilities=["database_read"],
        enabled_by_default=False,
        safety_level="medium",
        kind="system",
    )

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        return "banco de dados" in normalized or "database" in normalized

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        return [PluginTask(id="database-1", plugin_id=self.descriptor.id, query=text.strip(), critical=True)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=False,
            summary="Plugin de banco de dados ainda nao foi conectado.",
            errors=["not_implemented"],
            persistable=False,
        )


class YoutubePlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="youtube",
        display_name="YouTube",
        capabilities=["youtube_lookup"],
        enabled_by_default=False,
        safety_level="medium",
        kind="media",
    )

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        return "youtube" in normalized or "video" in normalized

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        return [PluginTask(id="youtube-1", plugin_id=self.descriptor.id, query=text.strip(), critical=False)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=False,
            summary="Plugin de YouTube ainda nao foi implementado nesta arquitetura.",
            errors=["not_implemented"],
            persistable=False,
        )
