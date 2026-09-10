from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if "ddgs" not in sys.modules:
    fake_ddgs = types.ModuleType("ddgs")
    setattr(fake_ddgs, "DDGS", object)
    sys.modules["ddgs"] = fake_ddgs

from tests.helpers import FakePlugin, FakeProvider, build_test_pdf, make_settings
from assistant_core.cache import TTLCache
from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.feedback_store import ResponseFeedbackStore
from assistant_core.orchestrator import AssistantOrchestrator
from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.stable_answer_store import StableAnswerStore
from assistant_core.training_store import TrainingExampleStore
from assistant_core.types import ChatTurn, ProviderResult
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin


class RecordingProvider(FakeProvider):
    def __init__(self, response_text: str = "Resposta gerada.") -> None:
        super().__init__()
        self.response_text = response_text
        self.recorded_prompts: list[list[dict[str, str]]] = []
        self.recorded_max_tokens: list[int | None] = []

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        self.recorded_prompts.append(list(messages))
        self.recorded_max_tokens.append(max_tokens)
        return ProviderResult(text=self.response_text, model_name="baseline-eval-provider", finish_reason="stop")


class BaselineEvaluationSuite(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.settings = make_settings(self.data_dir)
        self.provider = RecordingProvider()
        self.feedback_store = ResponseFeedbackStore(self.settings.feedback_db_path)
        self.training_store = TrainingExampleStore(self.settings.training_db_path)
        self.stable_store = StableAnswerStore(self.settings.knowledge_cache_db_path)
        self.state_store = PluginStateStore(self.settings.plugin_state_path, {"document_library": True, "web_search": True})

        # Setup document library with sample docs
        self.doc_store = DocumentLibraryStore(
            self.settings.document_library_db_path,
            files_dir=self.settings.document_library_files_dir,
        )
        self.doc_plugin = DocumentLibraryPlugin(self.doc_store)

        self.web_search_plugin = FakePlugin(
            "web_search",
            summary="resultado da busca web com informacoes recentes e dados atualizados",
            can_handle_result=False,
        )

        self.registry = PluginRegistry(
            self.settings,
            self.state_store,
            [self.doc_plugin, self.web_search_plugin],
        )

        self.orchestrator = AssistantOrchestrator(
            self.settings,
            self.provider,
            self.registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            stable_answer_store=self.stable_store,
            feedback_store=self.feedback_store,
        )

        # Seed sample documents into document library
        pdf_refund = build_test_pdf([
            "Manual de Politicas da Empresa. Capitulo 3: Reembolsos. "
            "Para o Plano Pro, a politica de reembolso integral e valida em ate 30 dias apos a contratacao. "
            "Apos 30 dias, sera cobrada uma taxa de cancelamento de 10% sobre o saldo remanescente."
        ])
        pdf_sla = build_test_pdf([
            "Acordo de Nivel de Servico (SLA) Corporativo. "
            "O Plano Pro garante atendimento de suporte tecnico em ate 2 horas com disponibilidade de 99.9%."
        ])

        self.doc_store.import_pdf("doc_refund.pdf", pdf_refund)
        self.doc_store.import_pdf("doc_sla.pdf", pdf_sla)

    async def asyncTearDown(self) -> None:
        self.temp_dir.cleanup()

    async def test_01_simple_chat(self) -> None:
        """Caso 1: Conversa simples ('Ola, tudo bem?')"""
        result = await self.orchestrator.answer("Ola, tudo bem?", "session-chat-1", [])
        self.assertIsNotNone(result)
        self.assertIsNotNone(result.answer)
        # Verify it did not invoke search plugins needlessly
        self.assertNotIn("web_search", result.decision.needed_plugins)
        self.assertNotIn("document_library", result.decision.needed_plugins)
        self.assertEqual(result.decision.action, "direct_answer")

    async def test_02_document_exact_terms(self) -> None:
        """Caso 2: Consulta a documento existente com termos exatos."""
        query = "Consulte no documento: qual e a politica de reembolso do Plano Pro?"
        result = await self.orchestrator.answer(query, "session-rag-exact", [])
        self.assertIsNotNone(result)
        self.assertIn("document_library", result.decision.needed_plugins)
        self.assertEqual(result.decision.action, "gather_evidence")
        self.assertTrue(len(self.provider.recorded_prompts) > 0)
        prompt_text = " ".join([m["content"] for m in self.provider.recorded_prompts[-1]])
        self.assertIn("30 dias", prompt_text)

    async def test_03_document_synonyms(self) -> None:
        """Caso 3: Consulta a documento existente com sinonimos / termos semanticamente equivalentes."""
        # Query uses synonyms: 'devolver a assinatura profissional e receber meu dinheiro'
        # Baseline BM25 returns 0 matches for these synonyms (demonstrates baseline limitation)
        chunks = self.doc_store.search_chunks("devolver assinatura profissional receber dinheiro de volta")
        # In baseline pure BM25 without query expansion, chunks is empty
        self.assertEqual(len(chunks), 0, "Baseline pure BM25 should show 0 chunks for untranslated synonyms")

    async def test_04_document_nonexistent_fact(self) -> None:
        """Caso 4: Pergunta sobre fato que NAO esta nos documentos."""
        query = "Consulte no documento: qual e o prazo de entrega do foguete espacial no Plano Pro?"
        result = await self.orchestrator.answer(query, "session-rag-nonexistent", [])
        self.assertIsNotNone(result)
        self.assertIn("document_library", result.decision.needed_plugins)
        # Verify system prompt instructs evidence grounding
        if self.provider.recorded_prompts:
            system_prompt = self.provider.recorded_prompts[-1][0]["content"]
            self.assertIn("evidencias", system_prompt.lower())

    async def test_05_web_search_required(self) -> None:
        """Caso 5: Pergunta que exige pesquisa web."""
        self.web_search_plugin.can_handle_result = True
        query = "Pesquise na internet qual foi a cotacao do dolar hoje"
        result = await self.orchestrator.answer(query, "session-web-1", [])
        self.assertIsNotNone(result)
        self.assertIn("web_search", result.decision.needed_plugins)
        self.assertEqual(result.decision.action, "gather_evidence")

    async def test_06_ambiguous_routing(self) -> None:
        """Caso 6: Pergunta ambigua."""
        query = "Mostre os detalhes da fatura"
        result = await self.orchestrator.answer(query, "session-ambiguous-1", [])
        self.assertIsNotNone(result)
        self.assertIsNotNone(result.decision)

    async def test_07_long_context_multi_turn(self) -> None:
        """Caso 7: Contexto longo (conversa com mais de 5 turnos)."""
        turns = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"Mensagem turno {i} sobre o topico de avaliacao."}
            for i in range(8)
        ]
        result = await self.orchestrator.answer("Resuma o que discutimos ate agora.", "session-long-1", turns)
        self.assertIsNotNone(result)
        self.assertTrue(len(self.provider.recorded_prompts) > 0)
        last_messages = self.provider.recorded_prompts[-1]
        self.assertTrue(len(last_messages) >= 2)

    async def test_08_multi_document_combination(self) -> None:
        """Caso 8: Combinacao de multiplos documentos (Reembolso + SLA)."""
        query = "Consulte nos documentos: quais sao as condicoes de reembolso e o tempo de resposta do suporte no Plano Pro?"
        result = await self.orchestrator.answer(query, "session-multi-doc-1", [])
        self.assertIsNotNone(result)
        self.assertIn("document_library", result.decision.needed_plugins)
        if self.provider.recorded_prompts:
            prompt_content = " ".join([m["content"] for m in self.provider.recorded_prompts[-1]])
            has_refund = "reembolso" in prompt_content.lower() or "30 dias" in prompt_content
            has_sla = "suporte" in prompt_content.lower() or "horas" in prompt_content
            self.assertTrue(has_refund or has_sla)


if __name__ == "__main__":
    unittest.main()
