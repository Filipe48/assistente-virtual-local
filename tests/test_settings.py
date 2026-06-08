from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT  # noqa: F401 - garante src/ no sys.path durante unittest direto.

from assistant_core.settings import load_settings, save_performance_mode, save_personality_settings


class SettingsTests(unittest.TestCase):
    def test_default_performance_mode_is_normal(self) -> None:
        root = Path(tempfile.mkdtemp())
        settings = load_settings(project_root=root)
        self.assertEqual(settings.performance_active_mode, "normal")
        self.assertEqual(settings.n_ctx, 4096)
        self.assertIn("light", settings.performance_modes)
        self.assertTrue(settings.training_enabled)
        self.assertEqual(settings.personality_active_style, "companheiro")
        self.assertIn("jarvis", settings.personality_styles)
        self.assertIn("sarcastico", settings.personality_styles)
        self.assertIn("zoeiro", settings.personality_styles)
        self.assertEqual(settings.training_db_path, (root / "data" / "training_examples.sqlite3").resolve())
        self.assertEqual(settings.training_model_path, (root / "data" / "training" / "auxiliary_router.json").resolve())
        self.assertEqual(settings.training_min_confidence, 0.42)
        self.assertTrue(settings.training_auto_use_trained_router)
        self.assertTrue(settings.training_curated_only)

    def test_saved_light_mode_applies_after_reload(self) -> None:
        root = Path(tempfile.mkdtemp())
        settings = load_settings(project_root=root)
        save_performance_mode(settings, "light")

        reloaded = load_settings(project_root=root)
        self.assertEqual(reloaded.performance_active_mode, "light")
        self.assertEqual(reloaded.n_ctx, 3072)
        self.assertEqual(reloaded.max_tokens, 320)
        self.assertEqual(reloaded.n_threads, 4)
        self.assertEqual(reloaded.max_parallel_plugin_tasks, 2)
        self.assertEqual(reloaded.session_context_turns, 6)

    def test_saved_personality_applies_after_reload(self) -> None:
        root = Path(tempfile.mkdtemp())
        settings = load_settings(project_root=root)
        save_personality_settings(settings, "jarvis", "Use humor seco e me chame pelo nome quando couber.")

        reloaded = load_settings(project_root=root)
        self.assertEqual(reloaded.personality_active_style, "jarvis")
        self.assertIn("humor seco", reloaded.personality_custom_instructions)


if __name__ == "__main__":
    unittest.main()
