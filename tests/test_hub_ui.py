from __future__ import annotations

import os
import time
import unittest

from tests.helpers import ROOT

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from apps.hub.window import HubApiClient, HubWindow


class FakeApiClient(HubApiClient):
    def __init__(self) -> None:
        self.knowledge_payload = {
            "items": [
                {
                    "id": "k1",
                    "display_query": "Me fale sobre o Pagani Utopia",
                    "answer_preview": "Resposta estavel sobre o carro.",
                    "updated_at": "2026-04-18T12:00:00+00:00",
                    "last_used_at": "2026-04-18T12:30:00+00:00",
                    "use_count": 4,
                    "status": "salva",
                    "source_count": 1,
                    "cache_origin": "stable_store",
                    "last_refresh_error": "",
                }
            ],
            "total": 1,
        }
        self.documents_payload = {
            "items": [
                {
                    "id": "d1",
                    "title": "manual_motor",
                    "original_filename": "manual_motor.pdf",
                    "page_count": 4,
                    "status": "pronto",
                    "updated_at": "2026-04-18T12:00:00+00:00",
                    "last_error": "",
                }
            ],
            "total": 1,
        }
        self.training_payload = {
            "items": [
                {
                    "id": "t1",
                    "query": "Quais sao as especificacoes do Samsung S25 FE?",
                    "answer_preview": "Usar busca web para ficha tecnica atual.",
                    "expected_action": "gather_evidence",
                    "expected_plugins": ["web_search"],
                    "expected_flags": ["produto_atual"],
                    "style_tags": ["objetivo"],
                    "risk_tags": [],
                    "quality_tags": ["resposta_boa"],
                    "status": "curated",
                    "created_at": "2026-04-20T12:00:00+00:00",
                    "updated_at": "2026-04-20T12:00:00+00:00",
                }
            ],
            "total": 1,
            "counts": {"curated": 1, "draft": 0, "rejected": 0, "total": 1},
        }
        self.training_status_payload = {
            "enabled": True,
            "curated_only": True,
            "auto_use_trained_router": True,
            "db_path": "data/training_examples.sqlite3",
            "counts": {"curated": 1, "draft": 0, "rejected": 0, "total": 1},
            "router": {
                "enabled": True,
                "model_exists": True,
                "model_path": "data/training/auxiliary_router.json",
                "min_confidence": 0.42,
                "version": 1,
                "trained_at": "2026-04-20T12:00:00+00:00",
                "example_count": 1,
            },
        }
        self.music_library_snapshot = {
            "ok": True,
            "message": "",
            "roots": [
                {"id": "saved_music", "label": "Musicas salvas", "path": r"C:\musicas_salvas", "exists": True},
                {"id": "playlists", "label": "Playlists", "path": r"C:\playlists", "exists": True},
            ],
            "current_path": r"C:\musicas_salvas",
            "parent_path": r"C:\\",
            "items": [
                {"name": "album", "path": r"C:\musicas_salvas\album", "kind": "directory", "is_dir": True, "extension": ""},
                {"name": "faixa.mp3", "path": r"C:\musicas_salvas\faixa.mp3", "kind": "audio", "is_dir": False, "extension": ".mp3"},
            ],
        }
        self.music_snapshot = {
            "plugin_enabled": True,
            "bridge_available": True,
            "state": "tocando",
            "current_track": "Faixa teste",
            "artist": "Artista teste",
            "queue": [
                {"id": "q1", "titulo_original": "Fila 1", "artista": "Artista A", "origem": "youtube"},
                {"id": "q2", "titulo_original": "Fila 2", "artista": "Artista B", "origem": "local"},
            ],
            "history": [
                {"id": "h1", "titulo_original": "Historico 1", "motivo": "track_finished", "ts": 1},
            ],
            "pending_downloads": [
                {"id": "d1", "source": "download", "kind": "search"},
            ],
            "download_in_progress": {},
            "volume_percent": 80,
            "playback_backend": "pygame",
            "output_device_label": "Padrao do sistema",
            "duration_ms": 180000,
            "position_ms": 60000,
            "can_seek": True,
        }
        self.performance_payload = {
            "active_mode": "normal",
            "default_mode": "normal",
            "available_modes": [{"id": "normal", "label": "Normal"}, {"id": "light", "label": "Leve"}],
            "limits": {
                "n_ctx": 4096,
                "max_tokens": 384,
                "n_threads": 8,
                "n_gpu_layers": 0,
                "max_parallel_plugin_tasks": 3,
                "session_context_turns": 8,
            },
        }
        self.feedback_payload = {
            "enabled": True,
            "db_path": "data/response_feedback.sqlite3",
            "max_prompt_examples": 3,
            "counts": {"like": 2, "dislike": 1, "total": 3},
        }

    def health(self):
        return {"ok": True}

    def status(self):
        return {
            "provider": {"loaded": False, "model_name": "fake-provider"},
            "performance": dict(self.performance_payload),
            "sessions": {"count": 1, "last_session_id": "sessao-1"},
            "training": dict(self.training_status_payload),
            "feedback": dict(self.feedback_payload),
            "music": {
                **self.music_snapshot,
            },
        }

    def set_performance_mode(self, mode: str):
        self.performance_payload["active_mode"] = mode
        self.performance_payload["limits"]["n_threads"] = 4 if mode == "light" else 8
        return {"ok": True, "message": f"performance::{mode}", "reloaded": False, "performance": dict(self.performance_payload)}

    def list_sessions(self):
        return [{"id": "sessao-1", "title": "Sessao teste", "turns": []}]

    def get_session(self, session_id: str):
        return {
            "id": session_id,
            "title": "Sessao teste",
            "turns": [
                {"id": "u1", "role": "user", "text": "Oi", "sources": [], "feedback": {}},
                {"id": "a1", "role": "assistant", "text": "Resposta inicial", "sources": [], "feedback": {}},
            ],
        }

    def send_message(self, session_id: str | None, message: str):
        return {
            "session_id": session_id or "sessao-1",
            "answer": "Resposta teste",
            "sources": [],
            "cache_origin": "stable_store",
            "assistant_turn_id": "a2",
        }

    def submit_turn_feedback(
        self,
        session_id: str,
        turn_id: str,
        *,
        reaction: str,
        note_text: str = "",
        improved_answer_text: str = "",
    ):
        return {
            "ok": True,
            "message": "feedback_saved",
            "item": {
                "id": "f1",
                "session_id": session_id,
                "turn_id": turn_id,
                "reaction": reaction,
                "note_text": note_text,
                "improved_answer_text": improved_answer_text,
                "updated_at": "2026-04-20T12:01:00+00:00",
            },
        }

    def knowledge_entries(self, query: str | None = None):
        return dict(self.knowledge_payload)

    def knowledge_refresh(self, entry_id: str):
        return {"ok": True, "message": f"knowledge_refreshed::{entry_id}", "item": self.knowledge_payload["items"][0]}

    def knowledge_delete(self, entry_id: str):
        self.knowledge_payload = {"items": [], "total": 0}
        return {"ok": True, "message": f"knowledge_deleted::{entry_id}"}

    def documents(self):
        return dict(self.documents_payload)

    def upload_document(self, path: str):
        return {"ok": True, "message": f"document_uploaded::{path}", "item": self.documents_payload["items"][0]}

    def reindex_document(self, document_id: str):
        return {"ok": True, "message": f"document_reindexed::{document_id}", "item": self.documents_payload["items"][0]}

    def delete_document(self, document_id: str):
        self.documents_payload = {"items": [], "total": 0}
        return {"ok": True, "message": f"document_deleted::{document_id}"}

    def training_examples(self, query: str | None = None):
        return dict(self.training_payload)

    def training_add_example(self, payload: dict):
        item = {
            "id": "t2",
            "query": payload.get("query", ""),
            "answer_preview": payload.get("ideal_answer", ""),
            "expected_action": payload.get("expected_action", "direct_answer"),
            "expected_plugins": payload.get("expected_plugins", []),
            "expected_flags": payload.get("expected_flags", []),
            "style_tags": payload.get("style_tags", []),
            "risk_tags": payload.get("risk_tags", []),
            "quality_tags": payload.get("quality_tags", []),
            "status": payload.get("status", "curated"),
            "created_at": "2026-04-20T12:00:00+00:00",
            "updated_at": "2026-04-20T12:00:00+00:00",
        }
        self.training_payload = {"items": [item], "total": 1, "counts": {"curated": 1, "draft": 0, "rejected": 0, "total": 1}}
        return {"ok": True, "message": "training_saved", "item": item}

    def training_delete_example(self, example_id: str):
        self.training_payload = {"items": [], "total": 0, "counts": {"curated": 0, "draft": 0, "rejected": 0, "total": 0}}
        return {"ok": True, "message": f"training_deleted::{example_id}"}

    def training_train_model(self):
        return {"ok": True, "message": "training_done", "status": dict(self.training_status_payload)}

    def training_status(self):
        return dict(self.training_status_payload)

    def list_plugins(self):
        return [
            {
                "id": "music_media",
                "display_name": "Musica e Midia",
                "kind": "media",
                "safety_level": "medium",
                "capabilities": ["music_commands"],
                "enabled": True,
            },
            {
                "id": "web_search",
                "display_name": "Busca Web",
                "kind": "retrieval",
                "safety_level": "medium",
                "capabilities": ["web_search"],
                "enabled": True,
            }
        ]

    def music_status(self):
        return dict(self.music_snapshot)

    def music_library(self, path: str | None = None):
        payload = dict(self.music_library_snapshot)
        if path:
            payload["current_path"] = path
        return payload

    def music_command(self, command: str):
        return {"ok": True, "message": f"executado::{command}", "snapshot": self.music_status()}

    def music_library_enqueue(self, path: str, *, play_now: bool = False):
        return {"ok": True, "message": f"local::{path}::{play_now}", "snapshot": self.music_status()}

    def music_queue_remove(self, item_id: str):
        self.music_snapshot["queue"] = [item for item in self.music_snapshot["queue"] if item.get("id") != item_id]
        return {"ok": True, "message": f"queue_removed::{item_id}", "snapshot": self.music_status()}

    def music_queue_reorder(self, ordered_ids):
        items = {item["id"]: item for item in self.music_snapshot["queue"]}
        self.music_snapshot["queue"] = [items[item_id] for item_id in ordered_ids if item_id in items]
        return {"ok": True, "message": "queue_reordered", "snapshot": self.music_status()}

    def music_download_remove(self, job_id: str):
        self.music_snapshot["pending_downloads"] = [item for item in self.music_snapshot["pending_downloads"] if item.get("id") != job_id]
        return {"ok": True, "message": f"download_removed::{job_id}", "snapshot": self.music_status()}

    def music_download_clear(self):
        self.music_snapshot["pending_downloads"] = []
        return {"ok": True, "message": "downloads_cleared", "snapshot": self.music_status()}

    def music_set_volume(self, percent: int):
        self.music_snapshot["volume_percent"] = percent
        return {"ok": True, "message": f"volume::{percent}", "snapshot": self.music_status()}

    def music_seek(self, position_ms: int):
        self.music_snapshot["position_ms"] = position_ms
        return {"ok": True, "message": f"seek::{position_ms}", "snapshot": self.music_status()}


class HubSmokeTests(unittest.TestCase):
    def _pump_events(self, app: QApplication, *, seconds: float = 1.0) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def test_window_builds_without_auto_connect(self) -> None:
        app = QApplication.instance() or QApplication([])
        window = HubWindow(api_client=FakeApiClient(), auto_connect=False)
        window._on_status_loaded(window.api_client.status())
        window._on_sessions_loaded(window.api_client.list_sessions())
        window._on_plugins_loaded(window.api_client.list_plugins())
        window._on_music_status_loaded(window.api_client.music_status())
        window._on_music_library_loaded(window.api_client.music_library())
        window._on_knowledge_entries_loaded(window.api_client.knowledge_entries())
        window._on_documents_loaded(window.api_client.documents())
        window._on_training_status_loaded(window.api_client.training_status())
        window._on_training_examples_loaded(window.api_client.training_examples())
        window._on_session_loaded(window.api_client.get_session("sessao-1"))
        self.assertEqual(window.tabs.count(), 8)
        self.assertEqual(window.plugins_table.rowCount(), 2)
        self.assertEqual(window.music_plugin_status_label.text(), "Ativo")
        self.assertEqual(window.music_queue_list.count(), 2)
        self.assertEqual(window.music_history_list.count(), 1)
        self.assertEqual(window.music_downloads_list.count(), 1)
        self.assertEqual(window.music_tabs.count(), 4)
        self.assertEqual(window.music_library_list.count(), 2)
        self.assertEqual(window.memory_list.count(), 1)
        self.assertEqual(window.documents_list.count(), 1)
        self.assertEqual(window.training_list.count(), 1)
        self.assertEqual(window.music_progress_slider.maximum(), 180000)
        self.assertIn("Normal", window.performance_mode_label.text())
        self.assertEqual(window.sessions_list.count(), 1)
        self.assertEqual(len(window._chat_bubbles), 2)
        self.assertIn("3 referências", window.sidebar_feedback_label.text())
        window.close()
    def test_window_auto_connect_loads_background_requests_and_selected_tabs(self) -> None:
        app = QApplication.instance() or QApplication([])
        window = HubWindow(api_client=FakeApiClient(), auto_connect=True)

        self._pump_events(app, seconds=1.2)
        self.assertEqual(window.api_status_label.text(), "Online")
        self.assertEqual(window.sessions_list.count(), 1)
        self.assertIn("fake-provider", window.model_status_label.text())

        window.tabs.setCurrentWidget(window.music_tab)
        self._pump_events(app, seconds=0.8)
        self.assertEqual(window.music_plugin_status_label.text(), "Ativo")
        self.assertEqual(window.music_queue_list.count(), 2)
        self.assertEqual(window.music_library_list.count(), 2)

        window.tabs.setCurrentWidget(window.training_tab)
        self._pump_events(app, seconds=0.8)
        self.assertEqual(window.training_list.count(), 1)
        self.assertIn("Treinamento: ativo", window.training_status_detail.toPlainText())

        window.tabs.setCurrentWidget(window.memory_tab)
        self._pump_events(app, seconds=0.8)
        self.assertEqual(window.memory_list.count(), 1)
        window.close()


if __name__ == "__main__":
    unittest.main()
