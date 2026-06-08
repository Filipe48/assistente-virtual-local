from __future__ import annotations

import unittest

from tests.helpers import make_settings

from assistant_core.legacy_music import LegacyMusicBridge


class FakeLegacyEngine:
    def __init__(self, snapshot: dict | None = None) -> None:
        self.snapshot = {
            "state": "parado",
            "current_track": "",
            "artist": "",
            "source_query": "",
            "queue": [],
            "history": [],
            "pending_downloads": [],
            "download_in_progress": {},
            "automatic_mode": False,
            "shuffle_mode": False,
            "repeat_mode": False,
            "has_current": False,
            "awaiting_auto_mode": False,
            "can_request_similar": False,
            "last_track_event": "",
            "position_ms": 0,
            "duration_ms": 0,
            "progress_available": False,
            "can_seek": False,
            "volume_percent": 80,
            "output_device_label": "Padrao do sistema",
            "playback_backend": "pygame",
        }
        if snapshot:
            self.snapshot.update(snapshot)
        self.add_calls: list[tuple[str, bool]] = []

    def get_snapshot(self) -> dict:
        return dict(self.snapshot)

    def adicionar_musica(self, query: str, tocar_agora: bool = False) -> str:
        self.add_calls.append((query, tocar_agora))
        if tocar_agora:
            self.snapshot["state"] = "tocando"
            self.snapshot["current_track"] = query
            self.snapshot["has_current"] = True
        else:
            queue = list(self.snapshot.get("queue") or [])
            queue.append(
                {
                    "id": f"q{len(queue) + 1}",
                    "titulo": query,
                    "titulo_original": query,
                    "artista": "Artista Teste",
                    "origem": "youtube",
                }
            )
            self.snapshot["queue"] = queue
        return f"add::{query}::{tocar_agora}"


class LegacyMusicBridgeTests(unittest.TestCase):
    def _make_bridge(self, snapshot: dict | None = None) -> tuple[LegacyMusicBridge, FakeLegacyEngine]:
        bridge = LegacyMusicBridge(make_settings())
        engine = FakeLegacyEngine(snapshot)
        bridge._ensure_loaded = lambda: engine  # type: ignore[method-assign]
        return bridge, engine

    def test_tocar_enqueues_when_track_is_already_playing(self) -> None:
        bridge, engine = self._make_bridge(
            {
                "state": "tocando",
                "current_track": "Faixa atual",
                "has_current": True,
            }
        )

        result = bridge.execute_command("tocar nova faixa")

        self.assertTrue(result.ok)
        self.assertEqual(engine.add_calls, [("nova faixa", False)])
        self.assertEqual(result.snapshot["queue"][0]["titulo_original"], "nova faixa")

    def test_tocar_starts_immediately_when_player_is_idle(self) -> None:
        bridge, engine = self._make_bridge()

        result = bridge.execute_command("tocar faixa livre")

        self.assertTrue(result.ok)
        self.assertEqual(engine.add_calls, [("faixa livre", True)])
        self.assertEqual(result.snapshot["current_track"], "faixa livre")

    def test_tocar_respects_existing_queue_and_downloads(self) -> None:
        bridge, engine = self._make_bridge(
            {
                "queue": [{"id": "q1", "titulo_original": "Esperando"}],
                "pending_downloads": [{"id": "d1", "source": "baixando"}],
            }
        )

        result = bridge.execute_command("tocar mais uma")

        self.assertTrue(result.ok)
        self.assertEqual(engine.add_calls, [("mais uma", False)])
        self.assertEqual(len(result.snapshot["queue"]), 2)


if __name__ == "__main__":
    unittest.main()
