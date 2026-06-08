from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.helpers import FakeMusicBridge, FakePlugin, FakeProvider, make_settings

if "ddgs" not in sys.modules:
    fake_ddgs = types.ModuleType("ddgs")
    setattr(fake_ddgs, "DDGS", object)
    sys.modules["ddgs"] = fake_ddgs

from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore
from assistant_plugins.builtin.music_media import MusicMediaPlugin


class MusicLibraryServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = make_settings(Path(tempfile.mkdtemp()))
        self.provider = FakeProvider()
        self.web_plugin = FakePlugin("web_search")
        self.music_bridge = FakeMusicBridge()
        self.music_plugin = MusicMediaPlugin(self.music_bridge)
        self.plugin_registry = PluginRegistry(
            self.settings,
            PluginStateStore(self.settings.plugin_state_path, {"web_search": True, "music_media": True}),
            [self.web_plugin, self.music_plugin],
        )
        self.service = AssistantApplication(
            settings=self.settings,
            provider=self.provider,
            plugin_registry=self.plugin_registry,
            session_store=SessionStore(self.settings.sessions_dir),
            music_bridge=self.music_bridge,
        )

    async def test_browse_music_library_lists_special_roots_and_entries(self) -> None:
        saved_music = self.settings.project_root / "musicas_salvas"
        playlists = self.settings.project_root / "playlists"
        saved_music.mkdir(parents=True, exist_ok=True)
        playlists.mkdir(parents=True, exist_ok=True)
        (saved_music / "album").mkdir(exist_ok=True)
        (saved_music / "faixa_local.mp3").write_bytes(b"audio")
        (playlists / "favoritas.txt").write_text("faixa local\n", encoding="utf-8")

        payload = await self.service.browse_music_library(str(saved_music))

        self.assertTrue(payload["ok"])
        self.assertEqual(Path(payload["current_path"]), saved_music.resolve())
        root_ids = {item["id"] for item in payload["roots"]}
        self.assertIn("saved_music", root_ids)
        self.assertIn("playlists", root_ids)
        item_kinds = {(item["name"], item["kind"]) for item in payload["items"]}
        self.assertIn(("album", "directory"), item_kinds)
        self.assertIn(("faixa_local.mp3", "audio"), item_kinds)

    async def test_enqueue_music_library_path_forwards_to_bridge(self) -> None:
        local_file = self.settings.project_root / "musicas_salvas" / "fila.mp3"
        local_file.parent.mkdir(parents=True, exist_ok=True)
        local_file.write_bytes(b"audio")

        payload = await self.service.enqueue_music_library_path(str(local_file), play_now=True)

        self.assertTrue(payload["ok"])
        self.assertEqual(self.music_bridge.local_enqueue_calls, [(str(local_file), True)])
        self.assertEqual(payload["snapshot"]["queue"][-1]["titulo_original"], local_file.name)

    async def test_browse_music_library_handles_missing_path(self) -> None:
        payload = await self.service.browse_music_library(str(self.settings.project_root / "nao_existe"))

        self.assertFalse(payload["ok"])
        self.assertIn("nao encontrei", payload["message"].lower())
        self.assertEqual(payload["items"], [])


if __name__ == "__main__":
    unittest.main()
