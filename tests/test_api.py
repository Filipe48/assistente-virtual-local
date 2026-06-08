from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import FakeMusicBridge, FakePlugin, FakeProvider, build_test_pdf, make_settings

from assistant_api.app import create_app
from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin
from assistant_plugins.builtin.music_media import MusicMediaPlugin


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        music_bridge = FakeMusicBridge()
        current_audio = settings.data_dir / "current-test.mp3"
        current_audio.write_bytes(b"fake-audio")
        music_bridge.current_audio_path = current_audio
        service = AssistantApplication(
            settings=settings,
            provider=provider,
            session_store=SessionStore(settings.sessions_dir),
            music_bridge=music_bridge,
        )
        music_plugin = MusicMediaPlugin(music_bridge)
        document_plugin = DocumentLibraryPlugin(service.document_store)  # type: ignore[arg-type]
        plugin_registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True, "music_media": True, "document_library": True}),
            [web_plugin, music_plugin, document_plugin],
        )
        service.plugin_registry = plugin_registry
        service.orchestrator.plugin_registry = plugin_registry
        self.service = service
        self.provider = provider
        self.client = TestClient(create_app(self.service))
        self.current_audio = current_audio

    def test_session_and_chat_endpoints(self) -> None:
        started = self.client.post("/session/start", json={"title": "Teste API"}).json()
        self.assertIn("session_id", started)

        response = self.client.post("/chat/message", json={"session_id": started["session_id"], "message": "Explique cache"}).json()
        self.assertEqual(response["session_id"], started["session_id"])
        self.assertIn("answer", response)
        self.assertIn("cache_origin", response)
        self.assertTrue(response["assistant_turn_id"])

        session = self.client.get(f"/session/{started['session_id']}").json()
        assistant_turn = next(turn for turn in session["turns"] if turn["role"] == "assistant")
        self.assertEqual(assistant_turn["id"], response["assistant_turn_id"])
        self.assertEqual(assistant_turn["feedback"], {})

    def test_feedback_endpoint_saves_feedback_on_assistant_turn(self) -> None:
        started = self.client.post("/session/start", json={"title": "Feedback"}).json()
        chat = self.client.post("/chat/message", json={"session_id": started["session_id"], "message": "Me fale sobre cache"}).json()
        assistant_turn_id = chat["assistant_turn_id"]

        feedback = self.client.post(
            f"/session/{started['session_id']}/turns/{assistant_turn_id}/feedback",
            json={
                "reaction": "dislike",
                "note_text": "Explique a diferenca entre cache local e remoto.",
                "improved_answer_text": "Cache guarda dados temporarios para acelerar leituras repetidas.",
            },
        )
        self.assertEqual(feedback.status_code, 200)
        self.assertTrue(feedback.json()["ok"])
        self.assertEqual(feedback.json()["item"]["reaction"], "dislike")
        self.assertTrue(feedback.json()["training"]["auto_trained"])
        self.assertEqual(feedback.json()["training"]["source_counts"]["feedback"], 1)

        session = self.client.get(f"/session/{started['session_id']}").json()
        assistant_turn = next(turn for turn in session["turns"] if turn["id"] == assistant_turn_id)
        self.assertEqual(assistant_turn["feedback"]["reaction"], "dislike")
        self.assertIn("cache local", assistant_turn["feedback"]["note_text"])
        self.assertIn("acelerar", assistant_turn["feedback"]["improved_answer_text"])

        training_status = self.client.get("/training/model/status").json()
        self.assertEqual(training_status["feedback_training_examples"], 1)
        self.assertGreaterEqual(training_status["router"]["example_count"], 1)

    def test_manual_training_uses_feedback_references(self) -> None:
        started = self.client.post("/session/start", json={"title": "Treino feedback"}).json()
        chat = self.client.post(
            "/chat/message",
            json={"session_id": started["session_id"], "message": "Quais sao as especificacoes do Galaxy S25 FE?"},
        ).json()

        self.client.post(
            f"/session/{started['session_id']}/turns/{chat['assistant_turn_id']}/feedback",
            json={
                "reaction": "like",
                "note_text": "",
                "improved_answer_text": "",
            },
        )
        trained = self.client.post("/training/model/train")

        self.assertEqual(trained.status_code, 200)
        payload = trained.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["source_counts"]["feedback"], 1)
        self.assertIn("web_search", payload["model"]["plugins"])

    def test_delete_session_endpoint_removes_old_conversation(self) -> None:
        started = self.client.post("/session/start", json={"title": "Para remover"}).json()
        session_id = started["session_id"]

        deleted = self.client.delete(f"/session/{session_id}")

        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["ok"])
        self.assertEqual(deleted.json()["deleted_session_id"], session_id)
        self.assertNotIn(session_id, {item["id"] for item in self.client.get("/session/list").json()})

        deleted_again = self.client.delete(f"/session/{session_id}")
        self.assertEqual(deleted_again.status_code, 404)

    def test_status_exposes_local_network_urls(self) -> None:
        response = self.client.get("/status")
        self.assertEqual(response.status_code, 200)
        api_status = response.json()["api"]
        self.assertEqual(api_status["host"], "0.0.0.0")
        self.assertEqual(api_status["port"], 8765)
        self.assertEqual(api_status["local_url"], "http://127.0.0.1:8765/")
        self.assertIsInstance(api_status["lan_urls"], list)
        self.assertIn("8765", api_status["firewall_hint"])
        performance = response.json()["performance"]
        self.assertEqual(performance["active_mode"], "normal")
        self.assertIn("light", {item["id"] for item in performance["available_modes"]})
        self.assertIn("n_threads", performance["limits"])
        self.assertTrue(response.json()["training"]["enabled"])
        self.assertIn("router", response.json()["training"])
        self.assertTrue(response.json()["feedback"]["enabled"])
        self.assertIn("total", response.json()["feedback"]["counts"])

    def test_performance_mode_endpoints_switch_and_persist(self) -> None:
        listed = self.client.get("/performance/mode")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["active_mode"], "normal")

        switched = self.client.post("/performance/mode", json={"mode": "light"})
        self.assertEqual(switched.status_code, 200)
        payload = switched.json()
        self.assertTrue(payload["ok"])
        self.assertFalse(payload["reloaded"])
        self.assertEqual(payload["performance"]["active_mode"], "light")
        self.assertTrue(self.service.settings.performance_state_path.exists())

        restored = self.client.post("/performance/mode", json={"mode": "normal"})
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["performance"]["active_mode"], "normal")

    def test_performance_mode_reloads_loaded_provider(self) -> None:
        enabled = self.client.post("/model/enable")
        self.assertEqual(enabled.status_code, 200)
        self.assertTrue(self.provider.loaded)

        switched = self.client.post("/performance/mode", json={"mode": "light"})
        self.assertEqual(switched.status_code, 200)
        payload = switched.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["reloaded"])
        self.assertEqual(payload["performance"]["active_mode"], "light")
        self.assertTrue(self.provider.loaded)
        self.assertEqual(self.provider.unload_calls, 1)
        self.assertGreaterEqual(self.provider.ensure_calls, 2)

    def test_diagnostics_errors_can_be_logged_listed_and_cleared(self) -> None:
        created = self.client.post(
            "/diagnostics/errors",
            json={"source": "web_button", "message": "botao falhou", "context": {"button": "teste"}},
        )
        self.assertEqual(created.status_code, 200)
        self.assertTrue(created.json()["ok"])

        listed = self.client.get("/diagnostics/errors")
        self.assertEqual(listed.status_code, 200)
        payload = listed.json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["source"], "web_button")
        self.assertIn("button", payload["items"][0]["context"])

        cleared = self.client.delete("/diagnostics/errors")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["removed"], 1)
        self.assertEqual(self.client.get("/diagnostics/errors").json()["total"], 0)

    def test_diagnostics_system_exposes_expected_groups(self) -> None:
        response = self.client.get("/diagnostics/system")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        for key in ("cpu", "memory", "disk", "gpu", "temperature", "network", "notes"):
            self.assertIn(key, payload)

    def test_personality_endpoints_switch_and_persist_style(self) -> None:
        listed = self.client.get("/personality")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["active_style"], "companheiro")

        switched = self.client.post(
            "/personality",
            json={"active_style": "jarvis", "custom_instructions": "Use humor seco."},
        )
        self.assertEqual(switched.status_code, 200)
        payload = switched.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["personality"]["active_style"], "jarvis")
        self.assertIn("humor seco", payload["personality"]["custom_instructions"])

        status = self.client.get("/status").json()
        self.assertEqual(status["personality"]["active_style"], "jarvis")

    def test_knowledge_endpoints(self) -> None:
        chat = self.client.post("/chat/message", json={"message": "Qual a diferenca entre RAM e armazenamento?"})
        self.assertEqual(chat.status_code, 200)

        listed = self.client.get("/knowledge/entries", params={"query": "RAM"})
        self.assertEqual(listed.status_code, 200)
        payload = listed.json()
        self.assertEqual(payload["total"], 1)
        entry_id = payload["items"][0]["id"]

        refreshed = self.client.post(f"/knowledge/entries/{entry_id}/refresh")
        self.assertEqual(refreshed.status_code, 200)
        self.assertTrue(refreshed.json()["ok"])
        self.assertEqual(refreshed.json()["item"]["id"], entry_id)

        deleted = self.client.delete(f"/knowledge/entries/{entry_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["ok"])

    def test_document_endpoints(self) -> None:
        uploaded = self.client.post(
            "/documents/upload",
            files={"file": ("manual_motor.pdf", build_test_pdf(["O motor entrega 864 cavalos."]), "application/pdf")},
        )
        self.assertEqual(uploaded.status_code, 200)
        item = uploaded.json()["item"]

        listed = self.client.get("/documents")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["total"], 1)

        chat = self.client.post("/chat/message", json={"message": 'No documento "manual_motor", quantos cavalos ele entrega?'})
        self.assertEqual(chat.status_code, 200)
        self.assertTrue(chat.json()["sources"])
        self.assertEqual(chat.json()["sources"][0]["page"], 1)

        reindexed = self.client.post(f"/documents/{item['id']}/reindex")
        self.assertEqual(reindexed.status_code, 200)
        self.assertIn("ok", reindexed.json())

        deleted = self.client.delete(f"/documents/{item['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["ok"])

    def test_training_endpoints_and_router_status(self) -> None:
        listed_empty = self.client.get("/training/examples")
        self.assertEqual(listed_empty.status_code, 200)
        self.assertEqual(listed_empty.json()["total"], 0)

        created = self.client.post(
            "/training/examples",
            json={
                "query": "Informacoes confiaveis sobre Galaxy S25 FE",
                "ideal_answer": "Use busca web para detalhes atuais.",
                "expected_action": "gather_evidence",
                "expected_plugins": ["web_search"],
                "expected_flags": ["produto_atual"],
                "style_tags": ["objetivo"],
                "quality_tags": ["resposta_boa"],
                "status": "curated",
            },
        )
        self.assertEqual(created.status_code, 200)
        item = created.json()["item"]

        listed = self.client.get("/training/examples", params={"query": "Galaxy"})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["total"], 1)
        self.assertEqual(listed.json()["counts"]["curated"], 1)

        trained = self.client.post("/training/model/train")
        self.assertEqual(trained.status_code, 200)
        self.assertTrue(trained.json()["ok"])
        self.assertTrue(trained.json()["status"]["router"]["model_exists"])

        status = self.client.get("/training/model/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()["router"]["example_count"], 1)

        deleted = self.client.delete(f"/training/examples/{item['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["ok"])

    def test_plugins_endpoint(self) -> None:
        response = self.client.get("/plugins")
        self.assertEqual(response.status_code, 200)
        plugins = response.json()
        ids = {item["id"] for item in plugins}
        self.assertIn("web_search", ids)
        self.assertIn("music_media", ids)

    def test_explain_endpoint(self) -> None:
        response = self.client.post("/orchestrator/explain", json={"message": "Qual o preco do dolar hoje?"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["decision"]["action"], "gather_evidence")

    def test_music_endpoints(self) -> None:
        status = self.client.get("/music/status")
        self.assertEqual(status.status_code, 200)
        self.assertTrue(status.json()["plugin_enabled"])
        self.assertTrue(status.json()["bridge_available"])
        self.assertTrue(status.json()["browser_audio_available"])
        self.assertIn("/music/current-audio", status.json()["browser_audio_url"])
        self.assertEqual(len(status.json()["queue"]), 2)

        current_audio = self.client.get("/music/current-audio")
        self.assertEqual(current_audio.status_code, 200)
        self.assertEqual(current_audio.content, b"fake-audio")
        self.assertIn("audio", current_audio.headers.get("content-type", ""))

        command = self.client.post("/music/command", json={"command": "tocar legiao urbana"})
        self.assertEqual(command.status_code, 200)
        payload = command.json()
        self.assertTrue(payload["ok"])
        self.assertIn("executado::tocar legiao urbana", payload["message"])
        self.assertEqual(payload["snapshot"]["current_track"], "legiao urbana")

        reorder = self.client.post("/music/queue/reorder", json={"ordered_ids": ["q2", "q1"]})
        self.assertEqual(reorder.status_code, 200)
        self.assertEqual(reorder.json()["snapshot"]["queue"][0]["id"], "q2")

        remove = self.client.post("/music/queue/remove", json={"item_id": "q1"})
        self.assertEqual(remove.status_code, 200)
        self.assertEqual(len(remove.json()["snapshot"]["queue"]), 1)

        volume = self.client.post("/music/volume", json={"percent": 33})
        self.assertEqual(volume.status_code, 200)
        self.assertEqual(volume.json()["snapshot"]["volume_percent"], 33)

        seek = self.client.post("/music/seek", json={"position_ms": 90000})
        self.assertEqual(seek.status_code, 200)
        self.assertEqual(seek.json()["snapshot"]["position_ms"], 90000)

        download_remove = self.client.post("/music/downloads/remove", json={"job_id": "d2"})
        self.assertEqual(download_remove.status_code, 200)
        self.assertEqual(download_remove.json()["snapshot"]["pending_downloads"], [])

    def test_pwa_routes(self) -> None:
        root = self.client.get("/")
        self.assertEqual(root.status_code, 200)
        self.assertIn("Assistente Orquestrador", root.text)

        manifest = self.client.get("/manifest.webmanifest")
        self.assertEqual(manifest.status_code, 200)
        self.assertIn("application/manifest+json", manifest.headers.get("content-type", ""))

        service_worker = self.client.get("/sw.js")
        self.assertEqual(service_worker.status_code, 200)
        self.assertIn("assistant-orchestrator-shell", service_worker.text)


if __name__ == "__main__":
    unittest.main()
