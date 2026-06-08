from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.helpers import FakeMusicBridge, FakeProvider, make_settings

if "ddgs" not in sys.modules:
    fake_ddgs = types.ModuleType("ddgs")
    setattr(fake_ddgs, "DDGS", object)
    sys.modules["ddgs"] = fake_ddgs

from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore


class KnowledgeServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = make_settings(Path(tempfile.mkdtemp()))
        self.provider = FakeProvider()
        self.music_bridge = FakeMusicBridge()
        self.service = AssistantApplication(
            settings=self.settings,
            provider=self.provider,
            plugin_registry=PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), []),
            session_store=SessionStore(self.settings.sessions_dir),
            music_bridge=self.music_bridge,
        )

    async def test_list_refresh_and_delete_knowledge_entries(self) -> None:
        created = await self.service.chat(None, "Qual a diferenca entre RAM e armazenamento?")
        listed = await self.service.list_knowledge_entries("RAM")

        self.assertEqual(created["cache_origin"], "live")
        self.assertEqual(listed["total"], 1)
        entry = listed["items"][0]

        refreshed = await self.service.refresh_knowledge_entry(entry["id"])
        after_refresh = await self.service.list_knowledge_entries("RAM")
        deleted = await self.service.delete_knowledge_entry(entry["id"])
        after_delete = await self.service.list_knowledge_entries("RAM")

        self.assertTrue(refreshed["ok"])
        self.assertEqual(refreshed["item"]["id"], entry["id"])
        self.assertEqual(after_refresh["total"], 1)
        self.assertEqual(after_refresh["items"][0]["id"], entry["id"])
        self.assertGreaterEqual(self.provider.generate_calls, 2)
        self.assertTrue(deleted["ok"])
        self.assertEqual(after_delete["total"], 0)


if __name__ == "__main__":
    unittest.main()
