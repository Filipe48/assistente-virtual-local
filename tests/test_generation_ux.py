from __future__ import annotations

import asyncio
import tempfile
import unittest
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from assistant_core.cache import TTLCache
from assistant_core.orchestrator import AssistantOrchestrator
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.plugin_state import PluginStateStore
from assistant_core.providers.base import LLMProvider
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore
from assistant_core.types import ProviderResult
from tests.helpers import make_settings


class UXMockStreamingProvider(LLMProvider):
    def __init__(self, chunks: list[str], *, finish_reason: str = "stop") -> None:
        self.chunks = list(chunks)
        self.finish_reason = finish_reason
        self.generate_calls = 0
        self.stream_calls = 0
        self.was_cancelled = False

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        return ProviderResult(
            text="".join(self.chunks),
            model_name="mock-ux-provider",
            finish_reason=self.finish_reason,
        )

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        self.stream_calls += 1
        try:
            for chunk in self.chunks:
                await asyncio.sleep(0.005)
                yield chunk
        except asyncio.CancelledError:
            self.was_cancelled = True
            raise

    async def classify(self, text: str) -> str:
        return "direct_answer"

    async def ensure_loaded(self) -> tuple[bool, str]:
        return True, "Loaded"

    async def unload(self) -> tuple[bool, str]:
        return True, "Unloaded"

    def status(self) -> dict[str, object]:
        return {"loaded": True, "model_name": "mock-ux-provider"}


class UXFailingProvider(LLMProvider):
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        raise RuntimeError("Erro intencional de teste durante inferencia.")

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        await asyncio.sleep(0.002)
        raise RuntimeError("Erro intencional de streaming.")
        yield ""

    async def classify(self, text: str) -> str:
        return "direct_answer"

    async def ensure_loaded(self) -> tuple[bool, str]:
        return True, "Loaded"

    async def unload(self) -> tuple[bool, str]:
        return True, "Unloaded"

    def status(self) -> dict[str, object]:
        return {"loaded": True, "model_name": "failing-ux-provider"}


class Phase7GenerationUXTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.settings = make_settings(self.tmp_dir)

    # Teste 1: Estado inicial e fluxo completo de eventos SSE
    async def test_01_sse_event_lifecycle_and_stages(self) -> None:
        chunks = ["A ", "inteligência ", "artificial ", "processou ", "corretamente."]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        steps_received: list[dict[str, Any]] = []
        tokens_received: list[str] = []
        final_result: dict[str, Any] = {}

        async for item in service.chat_stream(None, "Como funciona o sistema?"):
            evt_type = item.get("type")
            if evt_type == "step":
                steps_received.append(item.get("data", {}))
            elif evt_type == "token":
                tokens_received.append(item.get("data", {}).get("text", ""))
            elif evt_type == "result":
                final_result = item.get("data", {})

        self.assertTrue(len(steps_received) >= 2)
        stages = [s.get("stage") for s in steps_received]
        self.assertIn("deciding", stages)
        self.assertIn("generating", stages)
        self.assertIn("validating", stages)

        self.assertEqual("".join(tokens_received).strip(), final_result.get("answer"))
        self.assertEqual(final_result.get("answer"), "A inteligência artificial processou corretamente.")

    # Teste 2: Indicador de busca e evidências quando plugins são acionados
    async def test_02_evidence_gathering_step_emitted(self) -> None:
        provider = UXMockStreamingProvider(["Evidências encontradas."])
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        steps: list[dict[str, Any]] = []
        async for item in service.chat_stream(None, "no workspace leia o arquivo config"):
            if item["type"] == "step":
                steps.append(item["data"])

        stages = [s.get("stage") for s in steps]
        self.assertTrue(any("evidence" in st or "search" in st or "deciding" in st for st in stages if st))

    # Teste 3: Tokens chegam progressivamente e formam uma única resposta
    async def test_03_tokens_stream_smoothly_into_single_message(self) -> None:
        chunks = ["Token1", " Token2", " Token3", " Token4"]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        token_list: list[str] = []
        async for item in service.chat_stream(None, "Teste tokens"):
            if item["type"] == "token":
                token_list.append(item["data"]["text"])

        self.assertEqual(token_list, chunks)
        self.assertEqual("".join(token_list), "Token1 Token2 Token3 Token4")

    # Teste 4: Ausência de duplicação entre streaming e resultado final
    async def test_04_no_duplication_between_streaming_and_result(self) -> None:
        chunks = ["Texto ", "sem ", "duplicidade."]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        accumulated = ""
        result_answer = ""
        async for item in service.chat_stream(None, "Evite duplicar"):
            if item["type"] == "token":
                accumulated += item["data"]["text"]
            elif item["type"] == "result":
                result_answer = item["data"]["answer"]

        self.assertEqual(accumulated.strip(), result_answer)

    # Teste 5: Cancelamento / Parar encerra stream imediatamente sem erro fatal
    async def test_05_cancellation_aborts_cleanly(self) -> None:
        chunks = [f"Palavra-{i} " for i in range(50)]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        count = 0
        async for item in service.chat_stream(None, "Geração longa para cancelar"):
            if item["type"] == "token":
                count += 1
                if count >= 3:
                    break

        await asyncio.sleep(0.05)
        self.assertEqual(count, 3)

    # Teste 6: Tratamento gracioso de erros de inferência
    async def test_06_error_event_emitted_on_failure(self) -> None:
        provider = UXFailingProvider()
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        events: list[dict[str, Any]] = []
        async for item in service.chat_stream(None, "Provoque erro"):
            events.append(item)

        error_items = [e for e in events if e["type"] == "error"]
        self.assertTrue(len(error_items) >= 1)
        self.assertIn("message", error_items[0]["data"])

    # Teste 7: Resposta vazia tratada com segurança
    async def test_07_empty_response_handled_gracefully(self) -> None:
        provider = UXMockStreamingProvider([])
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        result_payload = None
        async for item in service.chat_stream(None, "Vazio"):
            if item["type"] == "result":
                result_payload = item["data"]

        self.assertIsNotNone(result_payload)
        self.assertIn("answer", result_payload)

    # Teste 8: Caracteres especiais em português e UTF-8
    async def test_08_portuguese_accentuation_and_utf8(self) -> None:
        chunks = ["Informação", " rápida", " sobre", " programação", " e", " matemática."]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        final_text = ""
        async for item in service.chat_stream(None, "Diga palavras acentuadas"):
            if item["type"] == "result":
                final_text = item["data"]["answer"]

        self.assertEqual(final_text, "Informação rápida sobre programação e matemática.")

    # Teste 9: Think tags filtradas para preservar a privacidade do raciocínio
    async def test_09_think_tags_filtered(self) -> None:
        chunks = ["<think>Pensando internamente...</think>Resposta visível ao usuário."]
        provider = UXMockStreamingProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Teste CoT", "session-cot", [])
        self.assertNotIn("<think>", result.answer)
        self.assertNotIn("Pensando internamente", result.answer)
        self.assertIn("Resposta visível ao usuário.", result.answer)

    # Teste 10: Histórico registra apenas a resposta final aprovada
    async def test_10_history_persistence_clean(self) -> None:
        chunks = ["Uma ", "única ", "resposta ", "no ", "banco."]
        provider = UXMockStreamingProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(settings=self.settings, provider=provider, session_store=session_store)

        session = session_store.create("Histórico UX")
        async for _ in service.chat_stream(session.id, "Qual a resposta?"):
            pass

        reloaded = session_store.get(session.id)
        self.assertIsNotNone(reloaded)
        self.assertEqual(len(reloaded.turns), 2)
        self.assertEqual(reloaded.turns[0].text, "Qual a resposta?")
        self.assertEqual(reloaded.turns[1].text, "Uma única resposta no banco.")
