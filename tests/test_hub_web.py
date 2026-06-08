from __future__ import annotations

import unittest

from tests.helpers import make_settings

from apps.hub_web.window import api_process_environment, local_web_url, project_python


class HubWebTests(unittest.TestCase):
    def test_local_web_url_uses_loopback_even_when_api_binds_to_lan(self) -> None:
        settings = make_settings()
        settings.api_host = "0.0.0.0"
        settings.api_port = 8765

        self.assertEqual(local_web_url(settings), "http://127.0.0.1:8765/")

    def test_api_process_environment_adds_project_paths(self) -> None:
        settings = make_settings()

        env = api_process_environment(settings.project_root)

        self.assertIn(str(settings.project_root / "src"), env["PYTHONPATH"])
        self.assertIn(str(settings.project_root), env["PYTHONPATH"])

    def test_project_python_prefers_project_venv_when_present(self) -> None:
        settings = make_settings()
        venv_python = settings.project_root / ".venv" / "Scripts" / "python.exe"
        venv_python.parent.mkdir(parents=True, exist_ok=True)
        venv_python.write_text("", encoding="utf-8")

        self.assertEqual(project_python(settings.project_root), str(venv_python))


if __name__ == "__main__":
    unittest.main()
