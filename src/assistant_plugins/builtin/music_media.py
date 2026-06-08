from __future__ import annotations

from assistant_core.legacy_music import LegacyMusicBridge
from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask


class MusicMediaPlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="music_media",
        display_name="Musica e Midia",
        capabilities=["music_commands", "music_queue", "music_history", "youtube_audio"],
        enabled_by_default=False,
        safety_level="medium",
        kind="media",
    )

    def __init__(self, bridge: LegacyMusicBridge) -> None:
        self.bridge = bridge

    def can_handle(self, text: str) -> bool:
        return self.bridge.is_music_command(text)

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        return [PluginTask(id="music-command-1", plugin_id=self.descriptor.id, query=text.strip(), cache_ttl_s=0)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        result = self.bridge.execute_command(task.query)
        snapshot = result.snapshot
        current_track = snapshot.get("current_track") or "-"
        state = snapshot.get("state") or "parado"
        summary = f"{result.message} Estado atual: {state}. Faixa atual: {current_track}."
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=result.ok,
            summary=summary,
            data={"snapshot": snapshot, "message": result.message},
            direct_response=result.message,
            persistable=False,
        )
