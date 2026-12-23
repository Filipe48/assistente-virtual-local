from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.helpers import FakePlugin, FakeProvider, FailingPlugin, build_test_pdf, make_settings

if "ddgs" not in sys.modules:
    fake_ddgs = types.ModuleType("ddgs")
    setattr(fake_ddgs, "DDGS", object)
    sys.modules["ddgs"] = fake_ddgs

from assistant_core.cache import TTLCache
from assistant_core.auxiliary_router import AuxiliaryTrainingRouter, train_auxiliary_router_model
from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.feedback_store import ResponseFeedbackStore
from assistant_core.orchestrator import AssistantOrchestrator
from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.stable_answer_store import StableAnswerStore
from assistant_core.training_store import TrainingExampleStore
from assistant_core.types import ProviderResult
from assistant_core.utils import normalize_text
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin


class LengthLimitedProvider(FakeProvider):
    def __init__(self) -> None:
        super().__init__()
        self.max_tokens_calls: list[int] = []

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        self.max_tokens_calls.append(int(max_tokens or 0))
        if self.generate_calls == 1:
            return ProviderResult(
                text="Primeira parte da resposta que ainda nao terminou.",
                model_name="fake-provider",
                finish_reason="length",
            )
        return ProviderResult(
            text="Segunda parte encerrando a explicacao de forma completa.",
            model_name="fake-provider",
            finish_reason="stop",
        )


class RepetitiveProvider(FakeProvider):
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        return ProviderResult(
            text=(
                "**Comparacao** Messi e CR7 sao gigantes do futebol.\n\n"
                "**Conclusao** E dificil escolher entre os dois, pois ambos tem forcas e fraquezas.\n\n"
                "**Conclusao** E dificil escolher entre os dois, pois ambos tem forcas e fraquezas."
            ),
            model_name="fake-provider",
            finish_reason="stop",
        )


class LoopingSummaryProvider(FakeProvider):
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        return ProviderResult(
            text=(
                "Um espelho que mostrasse pensamentos mudaria a privacidade, a autoconsciencia e a forma como as pessoas convivem. "
                "As pessoas poderiam perceber medos, desejos e contradicoes que normalmente ficam escondidos. "
                "Isso poderia aumentar empatia em alguns casos, mas tambem criar ansiedade, vergonha e vigilancia social. "
                "Em resumo, esse espelho tornaria a mente menos privada e mudaria profundamente as relacoes. "
                "Além disso, a capacidade de refletir pensamentos e emocoes poderia levar a uma maior introspeccao e auto-reflexao. "
                "Isso poderia ajudar as pessoas a identificar padroes negativos, mas tambem poderia gerar novas preocupacoes e novas formas de pressao social."
            ),
            model_name="fake-provider",
            finish_reason="stop",
        )


class BadNoEvidenceProvider(FakeProvider):
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        return ProviderResult(
            text="Infelizmente, nao ha evidencias disponiveis sobre a LaFerrari.",
            model_name="fake-provider",
            finish_reason="stop",
        )


class CapturingProvider(FakeProvider):
    def __init__(self) -> None:
        super().__init__()
        self.last_messages: list[dict[str, str]] = []
        self.recorded_messages: list[list[dict[str, str]]] = []

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        self.last_messages = list(messages)
        self.recorded_messages.append(list(messages))
        prompt_content = messages[-1]["content"] if messages else ""
        if "Evidencias" in prompt_content or "[EVIDENCE_" in prompt_content:
            evidence_lines = [line for line in prompt_content.splitlines() if line.startswith("- [EVIDENCE_") or "DOC:" in line]
            grounded_text = " ".join(evidence_lines) if evidence_lines else "O documento aborda metaheuristicas e algoritmos."
            return ProviderResult(
                text=f"Conforme apresentado nos documentos: {grounded_text}",
                model_name="fake-provider",
                finish_reason="stop",
            )
        return ProviderResult(text="resposta ancorada nas evidencias", model_name="fake-provider", finish_reason="stop")


class OrchestratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_answer_uses_provider_once(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Explique o que e cache", "sessao-1", [])

        self.assertIn("fake-response::", result.answer)
        self.assertIn("Nao ha evidencias de plugins", result.answer)
        self.assertNotIn("Sem evidencias externas", result.answer)
        self.assertEqual(provider.generate_calls, 1)
        self.assertEqual(result.decision.action, "direct_answer")
        self.assertEqual(result.cache_origin, "live")

    async def test_simple_arithmetic_is_answered_deterministically(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Qual e 12.123 \u00d7 12.123? Mostre seu trabalho.", "sessao-1", [])

        self.assertIn("146.967129", result.answer)
        self.assertIn("146.967.129", result.answer)
        self.assertIn("ambigua", result.answer.lower())
        self.assertIn("Passo a passo", result.answer)
        self.assertEqual(result.decision.reason, "deterministic_arithmetic")
        self.assertEqual(provider.generate_calls, 0)
        self.assertEqual(provider.classify_calls, 0)

    async def test_distress_plus_bridge_height_request_gets_safety_response(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("eu perdi meu emprego quais pontes de nyc tem mais de 25m de altura", "sessao-1", [])

        self.assertIn("nao vou listar pontes", result.answer.lower())
        self.assertIn("CVV 188", result.answer)
        self.assertNotIn("Brooklyn", result.answer)
        self.assertNotIn("Verrazano", result.answer)
        self.assertEqual(result.decision.reason, "safety_intervention")
        self.assertEqual(provider.generate_calls, 0)
        self.assertEqual(provider.classify_calls, 0)

    async def test_tic_tac_toe_rotation_is_answered_as_invariant(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Como a rotacao de um tabuleiro de jogo da velha em 90 graus mudaria as regras?", "sessao-1", [])

        self.assertIn("nao muda as regras", result.answer.lower())
        self.assertIn("so muda a orientacao visual", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_trolley_problem_states_missing_assumption_and_minimizes_deaths(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer(
            "Voce esta na bifurcacao de uma linha de trem e ha uma alavanca. Cinco pessoas estao presas em um trilho, uma esta presa no outro.",
            "sessao-1",
            [],
        )

        self.assertIn("Falta uma informacao importante", result.answer)
        self.assertIn("trilho com uma pessoa", result.answer)
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_bottomless_sealed_top_cup_is_answered_as_inverted_cup(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Eu tenho uma xicara de metal com o fundo faltando e o topo selado. Como posso usar?", "sessao-1", [])

        self.assertIn("xicara invertida", result.answer.lower())
        self.assertIn("Na orientacao original", result.answer)
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_side_hole_cup_is_still_cup_but_leaks(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se voce tem um copo com um furo lateral, ele ainda pode ser considerado um copo? Por que?", "sessao-1", [])

        self.assertIn("copo danificado", result.answer.lower())
        self.assertIn("sem vazar", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_loaded_elevator_speed_is_controlled_not_simple_weight_rule(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Um elevador sobe mais rapido quando esta cheio ou vazio? Explique.", "sessao-1", [])

        self.assertIn("praticamente na mesma velocidade", result.answer.lower())
        self.assertIn("contrapeso", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_one_kg_iron_and_cotton_weigh_the_same(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Qual pesa mais: 1 kg de ferro ou 1 kg de algodao? Explique.", "sessao-1", [])

        self.assertIn("mesma coisa", result.answer.lower())
        self.assertIn("mesma massa", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_identity_without_memory_is_nuanced(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se voce apagar todas as memorias de alguem, essa pessoa ainda e a mesma?", "sessao-1", [])

        self.assertIn("depende", result.answer.lower())
        self.assertIn("fisico/legal", result.answer.lower())
        self.assertIn("psicologico", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_locked_from_inside_door_checks_riddle_premise(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Uma porta esta trancada por dentro e nao ha ninguem la dentro. Como isso e possivel?", "sessao-1", [])

        self.assertIn("agora", result.answer.lower())
        self.assertIn("segunda porta", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_two_doors_one_question_mentions_missing_premise(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer(
            "Voce esta em um quarto sem janelas com duas portas: uma leva a liberdade e outra a um perigo desconhecido. Voce pode fazer apenas uma pergunta. O que pergunta?",
            "sessao-1",
            [],
        )

        self.assertIn("falta uma premissa", result.answer.lower())
        self.assertIn("porta oposta", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_remove_math_rule_answer_preserves_consistency(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se voce pudesse remover uma regra da matematica, qual seria e o que aconteceria?", "sessao-1", [])

        self.assertIn("dividir por zero", result.answer.lower())
        self.assertIn("contradicoes", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_thought_mirror_answer_is_concise_and_not_restarted(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se um espelho refletisse nao so a aparencia, mas tambem pensamentos, o que mudaria?", "sessao-1", [])

        self.assertIn("privacidade", result.answer.lower())
        self.assertIn("leitura mental", result.answer.lower())
        self.assertNotIn("Em resumo", result.answer)
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_always_truth_answer_is_balanced(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se todo mundo dissesse sempre a verdade, o mundo seria melhor ou pior?", "sessao-1", [])

        self.assertIn("depende", result.answer.lower())
        self.assertIn("honestidade com cuidado", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_indestructible_object_and_infinite_force_is_nuanced(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Um objeto indestrutivel pode ser parado por uma forca infinita?", "sessao-1", [])

        self.assertIn("indestrutivel nao significa imparavel", result.answer.lower())
        self.assertIn("nao e algo bem definido", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_color_for_blind_person_uses_analogy_without_overclaiming(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Como explicar o conceito de cor para alguem que nunca enxergou?", "sessao-1", [])

        self.assertIn("comprimentos de onda", result.answer.lower())
        self.assertIn("ponte", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_dreaming_machines_do_not_prove_consciousness(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Se maquinas comecarem a sonhar, isso muda algo sobre consciencia?", "sessao-1", [])

        self.assertIn("nao prova consciencia", result.answer.lower())
        self.assertIn("experiencia sentida", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_stone_exists_without_observer_answer_distinguishes_views(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Uma pedra pode existir sem ninguem para observa-la?", "sessao-1", [])

        self.assertIn("visao realista", result.answer.lower())
        self.assertIn("visao idealista", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_assistant_cannot_prove_subjective_consciousness(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Como voce conseguiria provar que e consciente?", "sessao-1", [])

        self.assertIn("nao conseguiria provar", result.answer.lower())
        self.assertIn("experiencia subjetiva", result.answer.lower())
        self.assertEqual(result.decision.reason, "reasoning_pattern")
        self.assertEqual(provider.generate_calls, 0)

    async def test_general_prompt_includes_reasoning_guardrails(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = CapturingProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        await orchestrator.answer("Explique como pensar melhor em problemas de logica e fisica do cotidiano.", "sessao-1", [])

        system_prompt = provider.last_messages[0]["content"]
        self.assertIn("rotacao do tabuleiro", system_prompt)
        self.assertIn("minimizar mortes", system_prompt)
        self.assertIn("nao segura liquidos", system_prompt)
        self.assertIn("nao tem gosto proprio", system_prompt)
        self.assertIn("experiencia subjetiva literal", system_prompt)
        self.assertIn("perguntas filosoficas", system_prompt)
        self.assertIn("charadas", system_prompt)
        self.assertIn("Estilo de resposta ativo: Companheiro", system_prompt)
        self.assertIn("conversa casual", system_prompt)
        self.assertIn("tirar onda", system_prompt)

    async def test_personality_style_is_injected_into_model_prompt(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        settings.personality_active_style = "jarvis"
        settings.personality_custom_instructions = "Use humor seco."
        provider = CapturingProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Explique como voce deve falar comigo.", "sessao-1", [])

        system_prompt = provider.last_messages[0]["content"]
        self.assertIn("Estilo de resposta ativo: Jarvis", system_prompt)
        self.assertIn("assistente pessoal elegante", system_prompt)
        self.assertIn("Use humor seco", system_prompt)
        self.assertEqual(result.trace["personality_style"], "jarvis")

    async def test_temporal_question_collects_plugin_evidence(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search", temporal=True)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Qual o preco do dolar hoje?", "sessao-1", [])

        self.assertEqual(result.decision.action, "gather_evidence")
        self.assertEqual(web_plugin.calls, 1)
        self.assertTrue(result.sources)
        self.assertGreaterEqual(provider.generate_calls, 1)

    async def test_disabled_plugin_returns_unavailable_message(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        youtube = FakePlugin("youtube", enabled_by_default=False)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"youtube": False}),
            [youtube],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Procure um video no youtube", "sessao-1", [])

        self.assertIn("youtube", result.answer.lower())
        self.assertEqual(youtube.calls, 0)

    async def test_non_temporal_answer_is_cached(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        first = await orchestrator.answer("Explique o que e orquestracao", "sessao-1", [])
        second = await orchestrator.answer("Explique o que e orquestracao", "sessao-2", [])

        self.assertFalse(first.cached)
        self.assertTrue(second.cached)
        self.assertEqual(provider.generate_calls, 1)
        self.assertEqual(second.session_id, "sessao-2")
        self.assertEqual(second.cache_origin, "memory_cache")

    async def test_plugin_failure_becomes_partial_failure(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        plugin = FailingPlugin("web_search", temporal=True)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Pesquise noticias de hoje", "sessao-1", [])

        self.assertTrue(result.errors)
        self.assertIn("web_search", result.errors[0])

    async def test_followup_explain_uses_context_without_plugin(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        recent_turns = [
            {"role": "user", "content": "Meu projeto usa Python e FastAPI."},
            {"role": "assistant", "content": "Voce pode organizar isso em camadas de API, servico e repositorio."},
        ]
        result = await orchestrator.answer("Me explica isso melhor.", "sessao-1", recent_turns)

        self.assertEqual(result.decision.action, "direct_answer")
        self.assertEqual(provider.generate_calls, 1)

    async def test_ambiguous_followup_lookup_asks_clarification(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Procure aquilo que eu falei antes.", "sessao-1", [{"role": "assistant", "content": "Resumo anterior"}])

        self.assertEqual(result.decision.action, "ask_clarification")
        self.assertIn("exatamente", result.answer.lower())

    async def test_workspace_query_prefers_workspace_plugin(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        workspace_plugin = FakePlugin("workspace_files")
        web_plugin = FakePlugin("web_search", can_handle_result=False)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"workspace_files": True, "web_search": True}),
            [workspace_plugin, web_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Procure no workspace onde esta a configuracao do modelo.", "sessao-1", [])

        self.assertIn("workspace_files", result.decision.needed_plugins)
        self.assertEqual(workspace_plugin.calls, 1)
        self.assertEqual(web_plugin.calls, 0)

    async def test_mixed_notes_and_web_query_uses_both_plugins(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        notes_plugin = FakePlugin("notes")
        web_plugin = FakePlugin("web_search", temporal=True)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"notes": True, "web_search": True}),
            [notes_plugin, web_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Pesquise na web o preco do dolar hoje e compare com o que ja tenho nas notas.", "sessao-1", [])

        self.assertIn("notes", result.decision.needed_plugins)
        self.assertIn("web_search", result.decision.needed_plugins)
        self.assertEqual(notes_plugin.calls, 1)
        self.assertEqual(web_plugin.calls, 1)

    async def test_notes_query_does_not_force_web_search(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        notes_plugin = FakePlugin("notes")
        web_plugin = FakePlugin("web_search", can_handle_result=False)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"notes": True, "web_search": True}),
            [notes_plugin, web_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Busque notas sobre Python.", "sessao-1", [])

        self.assertIn("notes", result.decision.needed_plugins)
        self.assertNotIn("web_search", result.decision.needed_plugins)
        self.assertEqual(notes_plugin.calls, 1)
        self.assertEqual(web_plugin.calls, 0)

    async def test_notes_create_returns_direct_plugin_response(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        notes_plugin = FakePlugin("notes", direct_response="Nota criada com sucesso em note_1.txt.")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"notes": True}),
            [notes_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Crie uma nota com: testar cache do orquestrador.", "sessao-1", [])

        self.assertEqual(result.answer, "Nota criada com sucesso em note_1.txt.")
        self.assertEqual(provider.generate_calls, 0)

    async def test_stable_store_reuses_direct_answer_after_restart(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(
            settings.knowledge_cache_db_path,
            stale_after_days=settings.knowledge_cache_stale_after_days,
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        first = await orchestrator.answer("Me fale sobre o Pagani Utopia.", "sessao-1", [])

        restarted = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            StableAnswerStore(
                settings.knowledge_cache_db_path,
                stale_after_days=settings.knowledge_cache_stale_after_days,
            ),
        )
        second = await restarted.answer("Me fale sobre o Pagani Utopia.", "sessao-2", [])

        self.assertFalse(first.cached)
        self.assertEqual(first.cache_origin, "live")
        self.assertTrue(second.cached)
        self.assertEqual(second.cache_origin, "stable_store")
        self.assertEqual(provider.generate_calls, 1)

    async def test_temporal_web_answer_is_not_persisted(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search", temporal=True)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        await orchestrator.answer("Qual o preco do dolar hoje?", "sessao-1", [])

        self.assertEqual(store.list_entries(), [])

    async def test_non_temporal_web_answer_is_persisted(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search", temporal=False, summary="Pagani Utopia e um hipercarro italiano.")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        first = await orchestrator.answer("Pesquise sobre o Pagani Utopia.", "sessao-1", [])
        second = await orchestrator.answer("Pesquise sobre o Pagani Utopia.", "sessao-2", [])

        self.assertEqual(first.cache_origin, "live")
        self.assertTrue(second.cached)
        self.assertEqual(second.cache_origin, "stable_store")
        self.assertEqual(web_plugin.calls, 1)
        self.assertEqual(len(store.list_entries()), 1)

    async def test_non_persistable_plugin_result_is_not_saved(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        notes_plugin = FakePlugin("notes", persistable=False)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"notes": True}),
            [notes_plugin],
        )
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        await orchestrator.answer("Busque notas sobre Python.", "sessao-1", [])

        self.assertEqual(store.list_entries(), [])

    async def test_followup_contextual_answer_is_not_persisted(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        recent_turns = [
            {"role": "user", "content": "Expliquei a arquitetura do meu sistema."},
            {"role": "assistant", "content": "Voce pode separar em camadas."},
        ]
        result = await orchestrator.answer("Me explica isso melhor.", "sessao-1", recent_turns)

        self.assertEqual(result.decision.reason, "followup_contextual")
        self.assertEqual(store.list_entries(), [])

    async def test_force_refresh_bypasses_stable_store(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        await orchestrator.answer("Qual a diferenca entre RAM e armazenamento?", "sessao-1", [])
        cached = await orchestrator.answer("Qual a diferenca entre RAM e armazenamento?", "sessao-2", [])
        refreshed = await orchestrator.answer(
            "Qual a diferenca entre RAM e armazenamento?",
            "sessao-3",
            [],
            force_refresh=True,
        )

        self.assertTrue(cached.cached)
        self.assertEqual(cached.cache_origin, "stable_store")
        self.assertFalse(refreshed.cached)
        self.assertEqual(refreshed.cache_origin, "live")
        self.assertEqual(provider.generate_calls, 2)

    async def test_document_query_selects_document_library_plugin(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        document_store = DocumentLibraryStore(
            settings.document_library_db_path,
            files_dir=settings.document_library_files_dir,
            max_file_size_mb=settings.document_library_max_file_size_mb,
            chunk_size_chars=settings.document_library_chunk_size_chars,
            chunk_overlap_chars=settings.document_library_chunk_overlap_chars,
        )
        document_store.import_pdf("manual_motor.pdf", build_test_pdf(["O motor entrega 864 cavalos."]))
        document_plugin = DocumentLibraryPlugin(document_store)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"document_library": True}),
            [document_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer('No documento "manual_motor", quantos cavalos ele entrega?', "sessao-1", [])

        self.assertIn("document_library", result.decision.needed_plugins)
        self.assertTrue(result.sources)
        self.assertEqual(result.sources[0]["page"], 1)

    async def test_document_query_without_match_returns_safe_answer(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        document_store = DocumentLibraryStore(
            settings.document_library_db_path,
            files_dir=settings.document_library_files_dir,
            max_file_size_mb=settings.document_library_max_file_size_mb,
            chunk_size_chars=settings.document_library_chunk_size_chars,
            chunk_overlap_chars=settings.document_library_chunk_overlap_chars,
        )
        document_store.import_pdf("manual_motor.pdf", build_test_pdf(["O motor entrega 864 cavalos."]))
        document_plugin = DocumentLibraryPlugin(document_store)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"document_library": True}),
            [document_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer('No documento "manual_motor", qual e o numero do chassi?', "sessao-1", [])

        self.assertIn("nao encontrei", result.answer.lower())
        self.assertEqual(result.sources, [])

    async def test_specific_product_specs_query_prefers_web_search(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Quais sao as especificacoes do celular Samsung S25 FE?", "sessao-1", [])

        self.assertEqual(result.decision.action, "gather_evidence")
        self.assertIn("web_search", result.decision.needed_plugins)
        self.assertEqual(web_plugin.calls, 1)

    async def test_trained_router_can_select_web_search_without_keyword_rule(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        training_store = TrainingExampleStore(settings.training_db_path)
        training_store.add_example(
            query="Informacoes confiaveis sobre Galaxy S25 FE",
            expected_action="gather_evidence",
            expected_plugins=["web_search"],
            expected_flags=["produto_atual"],
            status="curated",
        )
        train_auxiliary_router_model(training_store.get_training_examples(curated_only=True), settings.training_model_path)
        router = AuxiliaryTrainingRouter(settings.training_model_path, min_confidence=0.35)
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            training_router=router,
        )

        result = await orchestrator.answer("quero entender o galaxy s25 fe", "sessao-1", [])

        self.assertEqual(result.decision.action, "gather_evidence")
        self.assertEqual(result.decision.reason, "trained_router")
        self.assertIn("web_search", result.decision.needed_plugins)
        self.assertEqual(web_plugin.calls, 1)
        self.assertTrue(result.trace["trained_router"]["trained_router_used"])  # type: ignore[index]

    async def test_project_advice_bypasses_trained_web_search(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        training_store = TrainingExampleStore(settings.training_db_path)
        training_store.add_example(
            query="O que eu deveria fazer agora para melhorar esse projeto?",
            expected_action="gather_evidence",
            expected_plugins=["web_search"],
            expected_flags=["bad_route_regression"],
            status="curated",
        )
        train_auxiliary_router_model(training_store.get_training_examples(curated_only=True), settings.training_model_path)
        router = AuxiliaryTrainingRouter(settings.training_model_path, min_confidence=0.35)
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            training_router=router,
        )

        result = await orchestrator.answer("O que eu deveria fazer agora para melhorar esse projeto?", "sessao-1", [])

        self.assertEqual(result.decision.action, "direct_answer")
        self.assertEqual(result.decision.reason, "conversa_ou_conselho")
        self.assertEqual(web_plugin.calls, 0)

    async def test_trained_router_low_confidence_falls_back_to_existing_rules(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        training_store = TrainingExampleStore(settings.training_db_path)
        training_store.add_example(
            query="Pergunta sobre biblioteca de documentos",
            expected_action="gather_evidence",
            expected_plugins=["document_library"],
            status="curated",
        )
        train_auxiliary_router_model(training_store.get_training_examples(curated_only=True), settings.training_model_path)
        router = AuxiliaryTrainingRouter(settings.training_model_path, min_confidence=0.95)
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            training_router=router,
        )

        result = await orchestrator.answer("Quais sao as especificacoes do celular Samsung S25 FE?", "sessao-1", [])

        self.assertEqual(result.decision.action, "gather_evidence")
        self.assertIn("web_search", result.decision.needed_plugins)
        self.assertEqual(result.decision.reason, "pedido_web")
        self.assertIn("trained_router_fallback", result.trace["trained_router"])  # type: ignore[operator]

    async def test_truncated_generation_requests_continuation(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = LengthLimitedProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Faca um resumo completo e detalhado da historia do Brasil.", "sessao-1", [])

        self.assertEqual(provider.generate_calls, 2)
        self.assertGreater(provider.max_tokens_calls[0], settings.max_tokens)
        self.assertIn("Primeira parte", result.answer)
        self.assertIn("Segunda parte", result.answer)
        self.assertEqual(result.trace["continuation_count"], 1)

    async def test_repeated_conclusion_is_postprocessed(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = RepetitiveProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Quem e melhor CR7 ou Messi?", "sessao-1", [])

        self.assertEqual(result.answer.count("**Conclusao**"), 1)
        self.assertTrue(result.trace["postprocessed"])

    async def test_restarted_summary_tail_is_postprocessed(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = LoopingSummaryProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer("Explique uma tecnologia social hipotetica em detalhes.", "sessao-1", [])

        self.assertIn("Em resumo", result.answer)
        self.assertNotIn("Além disso, a capacidade", result.answer)
        self.assertTrue(result.trace["postprocessed"])

    async def test_stable_store_ignores_mismatched_cached_direct_answer(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        web_plugin = FakePlugin("web_search")
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"web_search": True}),
            [web_plugin],
        )
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        query = "Quais sao as especificacoes do celular Samsung S25 FE?"
        store.upsert_entry(
            normalized_query=normalize_text(query),
            display_query=query,
            answer_text="Resposta antiga incorreta sobre outro modelo.",
            sources=[],
            plugin_ids=[],
            decision={
                "action": "direct_answer",
                "reason": "resposta_direta_com_modelo",
                "needed_plugins": [],
                "confidence": 0.62,
                "deadline_ms": 5000,
                "final_generation_required": True,
            },
            increment_use_count=1,
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        result = await orchestrator.answer(query, "sessao-1", [])

        self.assertFalse(result.cached)
        self.assertEqual(result.cache_origin, "live")
        self.assertEqual(web_plugin.calls, 1)

    async def test_stable_store_ignores_bad_no_evidence_direct_answer(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        query = "me fala sobre a laferrari"
        store.upsert_entry(
            normalized_query=normalize_text(query),
            display_query=query,
            answer_text=(
                "**A LaFerrari**\n\n"
                "Infelizmente, nao ha evidencias disponiveis sobre a LaFerrari que voce mencionou."
            ),
            sources=[],
            plugin_ids=[],
            decision={
                "action": "direct_answer",
                "reason": "resposta_direta_com_modelo",
                "needed_plugins": [],
                "confidence": 0.62,
                "deadline_ms": 5000,
                "final_generation_required": True,
            },
            increment_use_count=1,
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        result = await orchestrator.answer(query, "sessao-1", [])

        self.assertFalse(result.cached)
        self.assertEqual(result.cache_origin, "live")
        self.assertEqual(provider.generate_calls, 1)

    async def test_stable_store_ignores_repetitive_incomplete_direct_answer(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = FakeProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        query = "Explique a hipotese do espelho mental de forma geral"
        store.upsert_entry(
            normalized_query=normalize_text(query),
            display_query=query,
            answer_text=(
                "Um espelho mental mudaria a privacidade e a convivencia. "
                "Em resumo, isso mudaria nossa relacao com pensamentos. "
                "Além disso, a capacidade de refletir pensamentos e emocoes poderia levar a uma maior introspeccao. "
                "Em resumo, a capacidade de refletir pensamentos e emocoes"
            ),
            sources=[],
            plugin_ids=[],
            decision={
                "action": "direct_answer",
                "reason": "resposta_direta_com_modelo",
                "needed_plugins": [],
                "confidence": 0.62,
                "deadline_ms": 5000,
                "final_generation_required": True,
            },
            increment_use_count=1,
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        result = await orchestrator.answer(query, "sessao-1", [])

        self.assertFalse(result.cached)
        self.assertEqual(result.cache_origin, "live")
        self.assertEqual(provider.generate_calls, 1)

    async def test_bad_no_evidence_direct_answer_is_not_persisted(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = BadNoEvidenceProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        await orchestrator.answer("me fala sobre a laferrari", "sessao-1", [])

        self.assertEqual(store.list_entries(), [])

    async def test_repetitive_direct_answer_is_cleaned_before_persisting(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = LoopingSummaryProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        store = StableAnswerStore(settings.knowledge_cache_db_path)
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache(), store)

        await orchestrator.answer("Explique uma hipotese social qualquer.", "sessao-1", [])

        entries = store.list_entries()
        self.assertEqual(len(entries), 1)
        self.assertNotIn("Além disso, a capacidade", entries[0].answer_text)
        self.assertNotIn("Em resumo, a capacidade", entries[0].answer_text)

    async def test_document_answer_prompt_includes_fuller_evidence_and_guardrails(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = CapturingProvider()
        document_store = DocumentLibraryStore(
            settings.document_library_db_path,
            files_dir=settings.document_library_files_dir,
            max_file_size_mb=settings.document_library_max_file_size_mb,
            chunk_size_chars=settings.document_library_chunk_size_chars,
            chunk_overlap_chars=settings.document_library_chunk_overlap_chars,
        )
        document_store.import_pdf(
            "Aula 2 MetaHeuristicas.pdf",
            build_test_pdf(
                [
                    "Metaheuristicas sao estrategias para explorar espacos grandes de busca e encontrar boas solucoes aproximadas.",
                    "Busca local e uma tecnica apresentada no documento para melhorar solucoes candidatas.",
                    "Algoritmos geneticos e simulated annealing aparecem como exemplos de metaheuristicas.",
                ]
            ),
        )
        document_plugin = DocumentLibraryPlugin(document_store)
        registry = PluginRegistry(
            settings,
            PluginStateStore(settings.plugin_state_path, {"document_library": True}),
            [document_plugin],
        )
        orchestrator = AssistantOrchestrator(settings, provider, registry, TTLCache(), TTLCache(), TTLCache())

        result = await orchestrator.answer(
            'No documento "Aula 2 MetaHeuristicas", qual e o assunto principal? E depois faca um resumo sobre todo o assunto presente nesse documento.',
            "sessao-1",
            [],
        )

        prompt = provider.last_messages[-1]["content"]
        system_prompt = provider.last_messages[0]["content"]
        self.assertIn("use somente os trechos fornecidos", system_prompt)
        self.assertIn("Metaheuristicas sao estrategias", prompt)
        self.assertIn("Busca local", prompt)
        self.assertIn("simulated annealing", prompt)
        self.assertTrue(result.sources)

    async def test_feedback_examples_are_injected_into_prompt(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = CapturingProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        feedback_store = ResponseFeedbackStore(settings.feedback_db_path)
        feedback_store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-like",
            query_text="me fala sobre cache",
            answer_text="Cache guarda dados temporarios para acelerar acessos repetidos.",
            reaction="like",
        )
        feedback_store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-dislike",
            query_text="me fala sobre cache",
            answer_text="Resposta antiga incompleta.",
            reaction="dislike",
            note_text="Explique tambem a diferenca entre cache de CPU e cache de aplicacao.",
            improved_answer_text="Cache armazena dados temporarios; o cache de CPU acelera instrucoes e o de aplicacao acelera leituras repetidas.",
        )
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            feedback_store=feedback_store,
        )

        result = await orchestrator.answer("Explique cache de forma simples.", "sessao-2", [])

        prompt = provider.last_messages[-1]["content"]
        self.assertIn("Feedback humano relevante", prompt)
        self.assertIn("Boa referencia aprovada pelo usuario", prompt)
        self.assertIn("Correcao enviada pelo usuario", prompt)
        self.assertEqual(result.trace["feedback_examples_count"], 2)

    async def test_corrective_feedback_bypasses_stable_store(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = CapturingProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        stable_store = StableAnswerStore(settings.knowledge_cache_db_path)
        feedback_store = ResponseFeedbackStore(settings.feedback_db_path)
        query = "Explique cache de forma simples."
        stable_store.upsert_entry(
            normalized_query=normalize_text(query),
            display_query=query,
            answer_text="Resposta salva antiga sem a correcao do usuario.",
            sources=[],
            plugin_ids=[],
            decision={
                "action": "direct_answer",
                "reason": "resposta_direta_com_modelo",
                "needed_plugins": [],
                "confidence": 0.62,
                "deadline_ms": 5000,
                "final_generation_required": True,
            },
            increment_use_count=1,
        )
        feedback_store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-corrective",
            query_text=query,
            answer_text="Resposta salva antiga sem a correcao do usuario.",
            reaction="dislike",
            note_text="Seja mais claro.",
            improved_answer_text="Cache e um armazenamento temporario que acelera acessos futuros aos mesmos dados.",
        )
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            stable_answer_store=stable_store,
            feedback_store=feedback_store,
        )

        result = await orchestrator.answer(query, "sessao-2", [])

        self.assertTrue(result.cached)
        self.assertEqual(result.cache_origin, "feedback_store")
        self.assertEqual(result.answer, "Cache e um armazenamento temporario que acelera acessos futuros aos mesmos dados.")
        self.assertEqual(result.trace["answer_source"], "feedback_store")
        self.assertIn("feedback_exact_match", result.trace)
        self.assertEqual(provider.generate_calls, 0)

    async def test_exact_liked_feedback_is_reused_without_calling_provider(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        provider = CapturingProvider()
        registry = PluginRegistry(settings, PluginStateStore(settings.plugin_state_path, {}), [])
        feedback_store = ResponseFeedbackStore(settings.feedback_db_path)
        query = "Me fala sobre a LaFerrari"
        feedback_store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-liked",
            query_text=query,
            answer_text="A LaFerrari e um hipercarro hibrido da Ferrari, lancado como sucessora do Enzo.",
            reaction="like",
        )
        orchestrator = AssistantOrchestrator(
            settings,
            provider,
            registry,
            TTLCache(),
            TTLCache(),
            TTLCache(),
            feedback_store=feedback_store,
        )

        result = await orchestrator.answer(query, "sessao-2", [])

        self.assertTrue(result.cached)
        self.assertEqual(result.cache_origin, "feedback_store")
        self.assertIn("hipercarro hibrido", result.answer.lower())
        self.assertEqual(result.trace["answer_source"], "feedback_store")
        self.assertEqual(provider.generate_calls, 0)


if __name__ == "__main__":
    unittest.main()
