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
from assistant_core.response_validator import ResponseValidator, ValidationResult
from assistant_core.service import AssistantApplication
from assistant_core.session_store import SessionStore
from assistant_core.types import ProviderResult
from tests.helpers import make_settings


class StreamingMockProvider(LLMProvider):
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
            model_name="mock-streaming-model",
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
        return {"loaded": True, "model_name": "mock-streaming-model"}


class ExplodingStreamProvider(LLMProvider):
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        raise RuntimeError("Falha catastrofica de inferencia.")

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        await asyncio.sleep(0.001)
        raise RuntimeError("Falha durante o streaming de tokens.")
        yield ""  # Generator syntax

    async def classify(self, text: str) -> str:
        return "direct_answer"

    async def ensure_loaded(self) -> tuple[bool, str]:
        return True, "Loaded"

    async def unload(self) -> tuple[bool, str]:
        return True, "Unloaded"

    def status(self) -> dict[str, object]:
        return {"loaded": True, "model_name": "exploding-model"}


class Phase6RealStreamingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.settings = make_settings(self.tmp_dir)

    # Teste 1: Streaming básico
    async def test_01_basic_streaming_chunks(self) -> None:
        chunks = ["Olá", " mundo", "!"]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        received_tokens: list[str] = []

        async def on_token(token: str) -> None:
            received_tokens.append(token)

        result = await orchestrator.answer(
            "Oi, tudo bem?",
            "session-test-1",
            [],
            token_callback=on_token,
        )

        self.assertEqual(received_tokens, ["Olá", " mundo", "!"])
        self.assertEqual(result.answer, "Olá mundo!")
        self.assertEqual(provider.stream_calls, 1)

    # Teste 2: Concatenação exata
    async def test_02_stream_concatenation_equals_final_answer(self) -> None:
        chunks = ["Python", " é", " uma", " linguagem", " poderosa", " e", " expressiva."]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        streamed: list[str] = []
        result = await orchestrator.answer(
            "O que é Python?",
            "session-test-2",
            [],
            token_callback=lambda token: streamed.append(token) or asyncio.sleep(0),
        )

        concatenated = "".join(streamed).strip()
        self.assertEqual(concatenated, result.answer)

    # Teste 3: Sem duplicação de tokens
    async def test_03_no_token_duplication(self) -> None:
        chunks = ["Passo 1", ", ", "Passo 2", ", ", "Passo 3."]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        emitted: list[str] = []
        result = await orchestrator.answer(
            "Liste os passos.",
            "session-test-3",
            [],
            token_callback=lambda token: emitted.append(token) or asyncio.sleep(0),
        )

        self.assertEqual(len(emitted), len(chunks))
        self.assertEqual(emitted, chunks)
        self.assertEqual(result.answer, "Passo 1, Passo 2, Passo 3.")

    # Teste 4: Ordem dos eventos e emissão final de result
    async def test_04_sse_event_order_and_final_result(self) -> None:
        chunks = ["Resposta", " progressiva", " via", " SSE."]
        provider = StreamingMockProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        event_sequence: list[str] = []
        token_texts: list[str] = []
        final_result: dict[str, Any] = {}

        async for item in service.chat_stream(None, "Explique o streaming SSE"):
            evt_type = item["type"]
            event_sequence.append(evt_type)
            if evt_type == "token":
                token_texts.append(item["data"]["text"])
            elif evt_type == "result":
                final_result = item["data"]

        self.assertIn("step", event_sequence)
        self.assertIn("token", event_sequence)
        self.assertIn("result", event_sequence)

        last_token_idx = max(i for i, t in enumerate(event_sequence) if t == "token")
        result_idx = event_sequence.index("result")
        self.assertGreater(result_idx, last_token_idx)

        self.assertEqual("".join(token_texts).strip(), final_result["answer"])

    # Teste 5: Validator com buffer completo
    async def test_05_validator_inspects_full_buffer(self) -> None:
        chunks = ["A", " gravidade", " atrai", " corpos", " com", " massa."]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        validator = ResponseValidator()
        orchestrator = AssistantOrchestrator(
            self.settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            validator=validator,
        )

        streamed: list[str] = []
        result = await orchestrator.answer(
            "Explique o conceito de gravidade",
            "session-test-5",
            [],
            token_callback=lambda token: streamed.append(token) or asyncio.sleep(0),
        )

        self.assertIn("validator_status", result.trace)
        self.assertEqual(result.answer, "A gravidade atrai corpos com massa.")

    # Teste 6: Validator rejeitando e retry
    async def test_06_validator_rejection_triggers_retry(self) -> None:
        class FlakyValidationProvider(LLMProvider):
            def __init__(self) -> None:
                self.call_count = 0

            async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
                self.call_count += 1
                if self.call_count == 1:
                    return ProviderResult(text="", model_name="flaky", finish_reason="stop")
                return ProviderResult(text="Resposta recuperada no retry.", model_name="flaky", finish_reason="stop")

            async def generate_stream(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> AsyncIterator[str]:
                self.call_count += 1
                if self.call_count == 1:
                    yield ""
                else:
                    yield "Resposta recuperada no retry."

            async def classify(self, text: str) -> str:
                return "direct_answer"

            async def ensure_loaded(self) -> tuple[bool, str]:
                return True, "Loaded"

            async def unload(self) -> tuple[bool, str]:
                return True, "Unloaded"

            def status(self) -> dict[str, object]:
                return {"loaded": True, "model_name": "flaky"}

        provider = FlakyValidationProvider()
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Pergunta para testar retry", "session-test-6", [])
        self.assertEqual(result.answer, "Resposta recuperada no retry.")
        self.assertGreaterEqual(result.trace.get("regeneration_count", 0), 1)

    # Teste 7: Resposta vazia tratada com segurança
    async def test_07_empty_response_handling(self) -> None:
        provider = StreamingMockProvider([])
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Pergunta vazia", "session-test-7", [])
        self.assertIsNotNone(result.answer)
        self.assertIn("validator_status", result.trace)

    # Teste 8: Erro durante streaming tratado e propagado
    async def test_08_error_during_streaming_propagated(self) -> None:
        provider = ExplodingStreamProvider()
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        events: list[dict[str, Any]] = []
        async for item in service.chat_stream(None, "Vai falhar"):
            events.append(item)

        error_events = [e for e in events if e["type"] == "error"]
        self.assertTrue(len(error_events) >= 1)
        self.assertIn("Falha", error_events[0]["data"]["message"])

    # Teste 9: Unicode e português
    async def test_09_unicode_and_portuguese_characters(self) -> None:
        chunks = [
            "Atenção: ",
            "configuração, ",
            "informação ",
            "e coração ",
            "são palavras com acentuação ",
            "em português (á, é, í, ó, ú, ê, õ, ç)."
        ]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        streamed_text = ""

        async def collect(token: str) -> None:
            nonlocal streamed_text
            streamed_text += token

        result = await orchestrator.answer("Teste unicode", "session-test-9", [], token_callback=collect)

        self.assertIn("Atenção:", result.answer)
        self.assertIn("configuração", result.answer)
        self.assertIn("coração", result.answer)
        self.assertIn("português", result.answer)
        self.assertEqual(streamed_text.strip(), result.answer)

    # Teste 10: Cancelamento / Desconexão
    async def test_10_cancellation_stops_stream(self) -> None:
        chunks = [f"Token-{i} " for i in range(100)]
        provider = StreamingMockProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        tokens_read = 0
        async for item in service.chat_stream(None, "Cancel me"):
            if item["type"] == "token":
                tokens_read += 1
                if tokens_read >= 3:
                    break

        await asyncio.sleep(0.05)
        self.assertEqual(tokens_read, 3)

    # Teste 11: Histórico não duplica mensagens parciais
    async def test_11_history_only_records_final_answer(self) -> None:
        chunks = ["Primeiro ", "segundo ", "terceiro ", "fim."]
        provider = StreamingMockProvider(chunks)
        session_store = SessionStore(self.settings.sessions_dir)
        service = AssistantApplication(
            settings=self.settings,
            provider=provider,
            session_store=session_store,
        )

        session_record = session_store.create("Histórico Test")
        session_id = session_record.id

        async for _ in service.chat_stream(session_id, "Contar até 3"):
            pass

        updated_session = session_store.get(session_id)
        self.assertIsNotNone(updated_session)
        self.assertEqual(len(updated_session.turns), 2)
        self.assertEqual(updated_session.turns[0].role, "user")
        self.assertEqual(updated_session.turns[0].text, "Contar até 3")
        self.assertEqual(updated_session.turns[1].role, "assistant")
        self.assertEqual(updated_session.turns[1].text, "Primeiro segundo terceiro fim.")

    # Teste 12: Telemetria de geração presente no trace
    async def test_12_telemetry_metrics_recorded(self) -> None:
        chunks = ["TokenA ", "TokenB ", "TokenC."]
        provider = StreamingMockProvider(chunks)
        registry = PluginRegistry(self.settings, PluginStateStore(self.settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(self.settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer(
            "Telemetria teste",
            "session-test-12",
            [],
            token_callback=lambda token: asyncio.sleep(0),
        )

        self.assertIn("generation_metrics", result.trace)
        metrics = result.trace["generation_metrics"]
        self.assertIn("ttft_ms", metrics)
        self.assertIn("generation_time_s", metrics)
        self.assertIn("chunk_count", metrics)
        self.assertIn("tokens_per_second", metrics)
        self.assertEqual(metrics["chunk_count"], 3)
