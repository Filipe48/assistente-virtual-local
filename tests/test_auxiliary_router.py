from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from assistant_core.auxiliary_router import AuxiliaryTrainingRouter, train_auxiliary_router_model
from assistant_core.training_store import TrainingExampleStore


class AuxiliaryRouterTests(unittest.TestCase):
    def test_train_and_predict_semantic_route(self) -> None:
        root = Path(tempfile.mkdtemp())
        store = TrainingExampleStore(root / "training.sqlite3")
        store.add_example(
            query="Informacoes confiaveis sobre Galaxy S25 FE",
            expected_action="gather_evidence",
            expected_plugins=["web_search"],
            expected_flags=["produto_atual"],
            style_tags=["objetivo"],
            status="curated",
        )
        store.add_example(
            query="Pergunta sobre aula de metaheuristicas salva",
            expected_action="gather_evidence",
            expected_plugins=["document_library"],
            expected_flags=["documento"],
            status="curated",
        )
        store.add_example(
            query="Rascunho que nao deve entrar no treino",
            expected_action="gather_evidence",
            expected_plugins=["notes"],
            status="draft",
        )

        model_path = root / "auxiliary_router.json"
        result = train_auxiliary_router_model(store.get_training_examples(curated_only=True), model_path)
        self.assertTrue(result["ok"])
        self.assertTrue(model_path.exists())

        router = AuxiliaryTrainingRouter(model_path, min_confidence=0.35)
        prediction = router.predict("quero entender o galaxy s25 fe", enabled_plugins={"web_search", "document_library"})

        self.assertIsNotNone(prediction)
        assert prediction is not None
        self.assertEqual(prediction.action, "gather_evidence")
        self.assertIn("web_search", prediction.needed_plugins)
        self.assertIn("produto_atual", prediction.flags)
        self.assertTrue(router.last_trace()["trained_router_used"])

    def test_low_confidence_falls_back(self) -> None:
        root = Path(tempfile.mkdtemp())
        store = TrainingExampleStore(root / "training.sqlite3")
        store.add_example(
            query="Pergunta sobre documentos",
            expected_action="gather_evidence",
            expected_plugins=["document_library"],
            status="curated",
        )
        model_path = root / "auxiliary_router.json"
        train_auxiliary_router_model(store.get_training_examples(curated_only=True), model_path)

        router = AuxiliaryTrainingRouter(model_path, min_confidence=0.8)
        prediction = router.predict("pergunta leve sobre documento qualquer", enabled_plugins={"document_library"})

        self.assertIsNone(prediction)
        self.assertEqual(router.last_trace()["trained_router_fallback"], "low_confidence")


if __name__ == "__main__":
    unittest.main()
