from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from assistant_core.context_manager import ContextBudget, ContextManager
from assistant_core.types import ProviderResult
from tests.helpers import FakeProvider, make_settings


class ExactTokenProvider(FakeProvider):
    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        return max(1, len(text) // 4)

    def count_messages_tokens(self, messages: list[dict[str, str]]) -> int:
        total = 3
        for msg in messages:
            total += 4 + self.count_tokens(msg.get("role", "")) + self.count_tokens(msg.get("content", ""))
        return total


class ContextManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.settings = make_settings(self.data_dir)
        self.provider = ExactTokenProvider()
        self.context_mgr = ContextManager(self.settings, self.provider)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_01_small_context(self) -> None:
        turns = [
            {"role": "user", "content": "Ola, tudo bem?"},
            {"role": "assistant", "content": "Ola! Tudo bem. Como posso ajudar?"},
        ]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Qual a capital da Franca?",
            system_prompt="Voce e um assistente prestativo.",
            recent_turns=turns,
            target_generation_tokens=256,
        )
        self.assertEqual(budget.history_turns_included, 2)
        self.assertEqual(budget.history_turns_removed, 0)
        self.assertEqual(len(messages), 4)
        self.assertFalse(budget.overflow_fallback_applied)
        self.assertGreater(budget.remaining_tokens, 0)

    def test_02_long_context_removes_oldest_first(self) -> None:
        self.settings.n_ctx = 300
        turns = [
            {"role": "user", "content": "MENSAGEM_ANTIGA_1 " * 40},
            {"role": "assistant", "content": "RESPOSTA_ANTIGA_1 " * 40},
            {"role": "user", "content": "MENSAGEM_RECENTE_2 " * 5},
            {"role": "assistant", "content": "RESPOSTA_RECENTE_2 " * 5},
        ]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Pergunta atual",
            system_prompt="System prompt curto.",
            recent_turns=turns,
            target_generation_tokens=64,
            min_response_tokens=32,
            safety_margin=16,
        )
        history_contents = [m["content"] for m in messages[1:-1]]
        self.assertTrue(any("MENSAGEM_RECENTE_2" in c for c in history_contents))
        self.assertFalse(any("MENSAGEM_ANTIGA_1" in c for c in history_contents))
        self.assertGreater(budget.history_turns_removed, 0)
        self.assertIn("Removido histórico", budget.removal_reason)

    def test_03_system_prompt_never_removed(self) -> None:
        self.settings.n_ctx = 200
        system_prompt = "Instrucao fundamental inviolavel."
        turns = [{"role": "user", "content": "Hist " * 50}, {"role": "assistant", "content": "Resp " * 50}]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Pergunta",
            system_prompt=system_prompt,
            recent_turns=turns,
            target_generation_tokens=32,
            min_response_tokens=16,
            safety_margin=16,
        )
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[0]["content"], system_prompt)

    def test_04_current_question_always_remains(self) -> None:
        user_question = "Qual o sentido da vida?"
        messages, budget, reserved = self.context_mgr.build_context(
            user_text=user_question,
            system_prompt="Sys",
            recent_turns=[],
            target_generation_tokens=128,
        )
        self.assertEqual(messages[-1]["role"], "user")
        self.assertIn(user_question, messages[-1]["content"])

    def test_05_evidence_priority_over_old_history(self) -> None:
        self.settings.n_ctx = 350
        evidence = ["[doc] Trecho muito relevante do documento sobre a garantia Pro. " * 5]
        turns = [
            {"role": "user", "content": "Conversa antiga de outro assunto " * 10},
            {"role": "assistant", "content": "Resposta antiga de outro assunto " * 10},
        ]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Pergunta sobre a garantia Pro",
            system_prompt="Instrucoes do sistema.",
            recent_turns=turns,
            evidence_lines=evidence,
            target_generation_tokens=64,
            min_response_tokens=32,
            safety_margin=16,
        )
        self.assertIn("garantia Pro", messages[-1]["content"])
        self.assertEqual(budget.evidence_tokens, self.context_mgr.count_tokens(evidence[0]) + 1)
        self.assertEqual(budget.history_turns_removed, 2)

    def test_06_excess_evidence_handling(self) -> None:
        self.settings.n_ctx = 300
        long_evidence = [
            f"[doc_{i}] Evidencia detalhada numero {i} contendo multiplos dados tecnicos adicionais. " * 5
            for i in range(10)
        ]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Pergunta",
            system_prompt="Sys",
            recent_turns=[],
            evidence_lines=long_evidence,
            target_generation_tokens=64,
            min_response_tokens=32,
            safety_margin=16,
        )
        self.assertTrue(budget.truncated_evidence)
        self.assertTrue(len(budget.truncation_notes) > 0)
        total_msg_tokens = self.context_mgr.count_messages_tokens(messages)
        self.assertLessEqual(total_msg_tokens + reserved, self.settings.n_ctx)

    def test_07_response_reserve_maintained(self) -> None:
        self.settings.n_ctx = 500
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Pergunta normal",
            system_prompt="Sys",
            recent_turns=[{"role": "user", "content": "u"}, {"role": "assistant", "content": "a"}],
            target_generation_tokens=256,
            min_response_tokens=128,
        )
        self.assertEqual(reserved, 256)
        self.assertEqual(budget.reserved_response_tokens, 256)

    def test_08_overflow_extreme_handling(self) -> None:
        self.settings.n_ctx = 200
        huge_question = "Pergunta gigantesca com milhares de caracteres " * 50
        messages, budget, reserved = self.context_mgr.build_context(
            user_text=huge_question,
            system_prompt="System prompt essencial.",
            recent_turns=[],
            target_generation_tokens=32,
            min_response_tokens=16,
            safety_margin=16,
        )
        self.assertTrue(budget.overflow_fallback_applied)
        total_msg_tokens = self.context_mgr.count_messages_tokens(messages)
        self.assertLessEqual(total_msg_tokens + reserved, self.settings.n_ctx)

    def test_09_message_structure_preserves_pairs(self) -> None:
        self.settings.n_ctx = 350
        turns = [
            {"role": "user", "content": "Turno 1 Pergunta " * 8},
            {"role": "assistant", "content": "Turno 1 Resposta " * 8},
            {"role": "user", "content": "Turno 2 Pergunta " * 4},
            {"role": "assistant", "content": "Turno 2 Resposta " * 4},
        ]
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Turno 3 Pergunta",
            system_prompt="Sys",
            recent_turns=turns,
            target_generation_tokens=64,
            min_response_tokens=32,
            safety_margin=16,
        )
        history_msgs = messages[1:-1]
        for i, msg in enumerate(history_msgs):
            expected_role = "user" if i % 2 == 0 else "assistant"
            self.assertEqual(msg["role"], expected_role)

    def test_10_eight_turns_scenario(self) -> None:
        self.settings.n_ctx = 3072
        turns = []
        for i in range(1, 9):
            turns.append({"role": "user", "content": f"Pergunta do usuario no turno {i}"})
            turns.append({"role": "assistant", "content": f"Resposta detalhada do assistente no turno {i}"})
        
        self.assertEqual(len(turns), 16)
        messages, budget, reserved = self.context_mgr.build_context(
            user_text="Resuma o que discutimos em todos os turnos anteriores.",
            system_prompt="Voce e um assistente de IA prestativo e confiavel.",
            recent_turns=turns,
            target_generation_tokens=256,
        )
        self.assertEqual(budget.history_turns_included, 16)
        self.assertEqual(budget.history_turns_removed, 0)
        self.assertEqual(len(messages), 18)
        self.assertIn("todos os turnos", messages[-1]["content"])
        self.assertGreater(budget.remaining_tokens, 2000)
        total_tokens = self.context_mgr.count_messages_tokens(messages)
        self.assertLessEqual(total_tokens + reserved, 3072)


if __name__ == "__main__":
    unittest.main()
