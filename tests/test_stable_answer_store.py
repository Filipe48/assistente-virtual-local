from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from assistant_core.stable_answer_store import StableAnswerStore


class StableAnswerStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.store = StableAnswerStore(self.root / "stable_answers.sqlite3", stale_after_days=30)

    def test_upsert_creates_and_updates_same_entry_without_duplication(self) -> None:
        created = self.store.upsert_entry(
            normalized_query="pagani utopia",
            display_query="Me fale sobre o Pagani Utopia",
            answer_text="Primeira resposta",
            sources=[{"label": "fonte-1", "url": "https://example.com/1", "snippet": "primeira"}],
            plugin_ids=["web_search"],
            decision={"action": "gather_evidence", "reason": "pedido_web", "needed_plugins": ["web_search"]},
        )

        updated = self.store.upsert_entry(
            normalized_query="pagani utopia",
            display_query="Me fale sobre o Pagani Utopia",
            answer_text="Resposta atualizada",
            sources=[{"label": "fonte-2", "url": "https://example.com/2", "snippet": "segunda"}],
            plugin_ids=["web_search"],
            decision={"action": "gather_evidence", "reason": "pedido_web", "needed_plugins": ["web_search"]},
        )

        entries = self.store.list_entries()
        self.assertEqual(created.id, updated.id)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].answer_text, "Resposta atualizada")
        self.assertGreaterEqual(entries[0].use_count, 2)

    def test_list_query_and_delete_entry(self) -> None:
        saved = self.store.upsert_entry(
            normalized_query="ram vs armazenamento",
            display_query="Qual a diferenca entre RAM e armazenamento?",
            answer_text="RAM guarda dados temporarios e armazenamento guarda dados persistentes.",
            sources=[],
            plugin_ids=[],
            decision={"action": "direct_answer", "reason": "resposta_direta_com_modelo", "needed_plugins": []},
        )

        filtered = self.store.list_entries("armazenamento")
        deleted = self.store.delete_entry(saved.id)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, saved.id)
        self.assertTrue(deleted)
        self.assertEqual(self.store.list_entries(), [])


if __name__ == "__main__":
    unittest.main()
