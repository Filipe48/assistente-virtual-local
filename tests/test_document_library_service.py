from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.helpers import FakeMusicBridge, FakeProvider, build_test_pdf, make_settings

if "ddgs" not in sys.modules:
    fake_ddgs = types.ModuleType("ddgs")
    setattr(fake_ddgs, "DDGS", object)
    sys.modules["ddgs"] = fake_ddgs

from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin


class DocumentLibraryServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = make_settings(Path(tempfile.mkdtemp()))
        self.provider = FakeProvider()
        self.music_bridge = FakeMusicBridge()
        self.service = AssistantApplication(
            settings=self.settings,
            provider=self.provider,
            session_store=SessionStore(self.settings.sessions_dir),
            music_bridge=self.music_bridge,
        )
        self.plugin_registry = PluginRegistry(
            self.settings,
            PluginStateStore(self.settings.plugin_state_path, {"document_library": True}),
            [DocumentLibraryPlugin(self.service.document_store)],  # type: ignore[arg-type]
        )
        self.service.plugin_registry = self.plugin_registry
        self.service.orchestrator.plugin_registry = self.plugin_registry

    async def test_upload_list_chat_and_delete_document(self) -> None:
        uploaded = await self.service.upload_document(
            "manual_motor.pdf",
            build_test_pdf(["O motor principal entrega 864 cavalos e usa combustao eficiente."]),
        )
        listed = await self.service.list_documents()
        self.assertTrue(uploaded["ok"])
        self.assertEqual(listed["total"], 1)

        response = await self.service.chat(None, 'No documento "manual_motor", quantos cavalos o motor entrega?')
        self.assertEqual(response["decision"]["action"], "gather_evidence")
        self.assertIn("document_library", response["decision"]["needed_plugins"])
        self.assertTrue(response["sources"])
        self.assertEqual(response["sources"][0]["page"], 1)

        deleted = await self.service.delete_document(uploaded["item"]["id"])
        after_delete = await self.service.list_documents()
        self.assertTrue(deleted["ok"])
        self.assertEqual(after_delete["total"], 0)

    async def test_question_without_match_returns_safe_answer(self) -> None:
        uploaded = await self.service.upload_document(
            "manual_motor.pdf",
            build_test_pdf(["O motor principal entrega 864 cavalos e usa combustao eficiente."]),
        )
        self.assertTrue(uploaded["ok"])

        response = await self.service.chat(None, 'No documento "manual_motor", qual e o numero do chassi?')
        self.assertFalse(response["sources"])
        self.assertIn("nao encontrei", response["answer"].lower())

    async def test_document_overview_query_uses_broad_context(self) -> None:
        uploaded = await self.service.upload_document(
            "Aula 2 MetaHeuristicas.pdf",
            build_test_pdf(
                [
                    "Metaheuristicas sao estrategias para explorar espacos grandes de busca e encontrar boas solucoes aproximadas.",
                    "O documento apresenta busca local, algoritmos geneticos e simulated annealing como exemplos praticos.",
                ]
            ),
        )
        self.assertTrue(uploaded["ok"])

        response = await self.service.chat(
            None,
            'No documento "Aula 2 MetaHeuristicas", qual e o assunto principal? E depois faca um resumo sobre todo o assunto presente nesse documento.',
        )

        self.assertIn("document_library", response["decision"]["needed_plugins"])
        self.assertTrue(response["sources"])
        self.assertGreaterEqual(len({item["page"] for item in response["sources"]}), 2)
        self.assertNotIn("nao encontrei", response["answer"].lower())


if __name__ == "__main__":
    unittest.main()
