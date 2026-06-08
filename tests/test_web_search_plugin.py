from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.helpers import make_settings

if "ddgs" not in sys.modules:
    try:
        import ddgs  # noqa: F401
    except ImportError:
        fake_ddgs = types.ModuleType("ddgs")
        setattr(fake_ddgs, "DDGS", object)
        sys.modules["ddgs"] = fake_ddgs

from assistant_core.plugins.contracts import PluginContext
from assistant_plugins.builtin.web_search import WebSearchPlugin


class WebSearchPluginTests(unittest.TestCase):
    def test_plan_preserves_exact_product_model_query(self) -> None:
        settings = make_settings(Path(tempfile.mkdtemp()))
        plugin = WebSearchPlugin()
        text = "Quais sao as especificacoes do celular Samsung S25 FE?"

        self.assertTrue(plugin.can_handle(text))
        task = plugin.plan(text, PluginContext(session_id="sessao-1", user_text=text, settings=settings))[0]

        self.assertIn("samsung s25 fe", task.query.lower())
        self.assertIn("especificacoes", task.query.lower())


if __name__ == "__main__":
    unittest.main()
