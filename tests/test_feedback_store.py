from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT  # noqa: F401

from assistant_core.feedback_store import ResponseFeedbackStore


class ResponseFeedbackStoreTests(unittest.TestCase):
    def test_save_feedback_updates_existing_turn_and_retrieves_relevant_entry(self) -> None:
        store = ResponseFeedbackStore(Path(tempfile.mkdtemp()) / "feedback.sqlite3")

        first = store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-1",
            query_text="Me fale sobre cache",
            answer_text="Cache acelera leituras repetidas.",
            reaction="like",
        )
        second = store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-1",
            query_text="Me fale sobre cache",
            answer_text="Cache acelera leituras repetidas.",
            reaction="dislike",
            note_text="Explique tambem a diferenca entre cache de CPU e cache de aplicacao.",
            improved_answer_text="Cache guarda dados temporarios; CPU e aplicacao usam cache em camadas diferentes.",
        )

        self.assertEqual(first.id, second.id)
        self.assertEqual(store.count_by_reaction()["dislike"], 1)
        self.assertEqual(store.count_by_reaction()["total"], 1)

        matches = store.find_relevant_entries("Explique cache de CPU", limit=2)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].reaction, "dislike")
        self.assertTrue(store.has_corrective_feedback("Explique cache de CPU"))

    def test_find_best_exact_entry_prefers_corrected_dislike(self) -> None:
        store = ResponseFeedbackStore(Path(tempfile.mkdtemp()) / "feedback.sqlite3")
        query = "Um trem viaja para o norte a 100 km/h e o vento sopra para o sul a 100 km/h. Para onde vai a fumaça do trem elétrico?"

        store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-like",
            query_text=query,
            answer_text="Resposta aprovada antiga.",
            reaction="like",
        )
        store.save_feedback(
            session_id="sessao-1",
            turn_id="turn-dislike",
            query_text=query,
            answer_text="Resposta incorreta antiga.",
            reaction="dislike",
            note_text="Lembre que trem elétrico não solta fumaça.",
            improved_answer_text="Não vai para lugar nenhum, porque trem elétrico não produz fumaça.",
        )

        best = store.find_best_exact_entry(query)

        self.assertIsNotNone(best)
        assert best is not None
        self.assertEqual(best.reaction, "dislike")
        self.assertIn("não produz fumaça", best.improved_answer_text)


if __name__ == "__main__":
    unittest.main()
