from __future__ import annotations

import importlib.metadata
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from assistant_core.plugin_state import PluginStateStore
from assistant_core.settings import AppSettings
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask


@dataclass(slots=True)
class PluginContext:
    session_id: str
    user_text: str
    settings: AppSettings


class AssistantPlugin(ABC):
    descriptor: PluginDescriptor

    @abstractmethod
    def can_handle(self, text: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        raise NotImplementedError

    @abstractmethod
    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        raise NotImplementedError


class PluginRegistry:
    def __init__(self, settings: AppSettings, state_store: PluginStateStore, plugins: list[AssistantPlugin]) -> None:
        self.settings = settings
        self.state_store = state_store
        self._plugins = {plugin.descriptor.id: plugin for plugin in plugins}
        self._load_external_plugins()

    def _load_external_plugins(self) -> None:
        try:
            entry_points = importlib.metadata.entry_points(group="assistant.plugins")
        except Exception:
            return
        for entry_point in entry_points:
            try:
                plugin_cls = entry_point.load()
                plugin = plugin_cls()
            except Exception:
                continue
            if isinstance(plugin, AssistantPlugin):
                self._plugins[plugin.descriptor.id] = plugin

    def list_plugins(self) -> list[PluginDescriptor]:
        state = self.state_store.load()
        descriptors: list[PluginDescriptor] = []
        for plugin in self._plugins.values():
            descriptor = PluginDescriptor(**plugin.descriptor.to_dict())
            descriptor.enabled = state.get(descriptor.id, descriptor.enabled_by_default)
            descriptors.append(descriptor)
        descriptors.sort(key=lambda item: item.id)
        return descriptors

    def get(self, plugin_id: str) -> AssistantPlugin | None:
        return self._plugins.get(plugin_id)

    def is_enabled(self, plugin_id: str) -> bool:
        state = self.state_store.load()
        plugin = self._plugins.get(plugin_id)
        if plugin is None:
            return False
        return state.get(plugin_id, plugin.descriptor.enabled_by_default)

    def set_enabled(self, plugin_id: str, enabled: bool) -> PluginDescriptor:
        plugin = self._plugins[plugin_id]
        self.state_store.set_enabled(plugin_id, enabled)
        descriptor = PluginDescriptor(**plugin.descriptor.to_dict())
        descriptor.enabled = enabled
        return descriptor

    def enabled_plugins(self, ids: list[str]) -> list[AssistantPlugin]:
        return [self._plugins[plugin_id] for plugin_id in ids if plugin_id in self._plugins and self.is_enabled(plugin_id)]
