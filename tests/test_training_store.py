from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from assistant_core.training_store import TrainingExampleStore


class TrainingStoreTests(unittest.TestCase):
    def test_add_list_export_and_delete_example(self) -> None:
        root = Path(tempfile.mkdtemp())
        store = TrainingExampleStore(root / "training.sqlite3")

        record = store.add_example(
            query="Quero entender o Galaxy S25 FE",
            ideal_answer="Use busca web para detalhes atuais.",
            expected_action="gather_evidence",
            expected_plugins=["web_search"],
            expected_flags=["produto_atual"],
            style_tags=["objetivo"],
            quality_tags=["resposta_boa"],
            status="curated",
        )

        listed = store.list_examples("galaxy")
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0].id, record.id)
        self.assertEqual(store.count_by_status()["curated"], 1)

        exported = store.export_jsonl(root / "exports" / "training.jsonl")
        self.assertTrue(exported.exists())
        self.assertIn("Galaxy S25 FE", exported.read_text(encoding="utf-8"))

        self.assertTrue(store.delete_example(record.id))
        self.assertEqual(store.list_examples(), [])

    def test_invalid_example_rejected(self) -> None:
        store = TrainingExampleStore(Path(tempfile.mkdtemp()) / "training.sqlite3")
        with self.assertRaises(ValueError):
            store.add_example(query="", expected_action="direct_answer")
        with self.assertRaises(ValueError):
            store.add_example(query="teste", expected_action="invalid")


if __name__ == "__main__":
    unittest.main()
