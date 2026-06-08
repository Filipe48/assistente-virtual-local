from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import requests

from assistant_core.settings import AppSettings, load_settings


def local_web_url(settings: AppSettings) -> str:
    """Return the browser-safe local URL even when the API listens on 0.0.0.0."""
    return f"http://127.0.0.1:{settings.api_port}/"


def project_python(project_root: Path) -> str:
    venv_python = project_root / ".venv" / "Scripts" / "python.exe"
    return str(venv_python if venv_python.exists() else Path(sys.executable))


def api_process_environment(project_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    pythonpath = env.get("PYTHONPATH", "")
    required_paths = [str(project_root / "src"), str(project_root)]
    env["PYTHONPATH"] = os.pathsep.join(required_paths + ([pythonpath] if pythonpath else []))
    return env


class ApiProcessManager:
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self.process: subprocess.Popen | None = None
        self.started_by_us = False

    @property
    def web_url(self) -> str:
        return local_web_url(self.settings)

    @property
    def health_url(self) -> str:
        return f"{self.web_url.rstrip('/')}/health"

    def is_ready(self) -> bool:
        try:
            response = requests.get(self.health_url, timeout=0.6)
            return response.ok
        except requests.RequestException:
            return False

    def start(self) -> None:
        if self.process and self.process.poll() is None:
            return
        root = self.settings.project_root
        self.process = subprocess.Popen(
            [project_python(root), "-m", "assistant_api.server"],
            cwd=str(root),
            env=api_process_environment(root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.started_by_us = True

    def ensure_ready(self, *, timeout_s: float = 60.0) -> bool:
        if self.is_ready():
            return True
        self.start()
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.is_ready():
                return True
            time.sleep(0.25)
        return False

    def stop(self) -> None:
        if self.started_by_us and self.process and self.process.poll() is None:
            self.process.terminate()


def run_webview2(settings: AppSettings) -> int:
    try:
        import webview
    except Exception as exc:
        raise RuntimeError("pywebview nao esta instalado neste ambiente.") from exc

    manager = ApiProcessManager(settings)
    if not manager.ensure_ready():
        raise RuntimeError("A API local nao respondeu em http://127.0.0.1:8765/.")

    try:
        webview.create_window(
            "Assistente Orquestrador",
            manager.web_url,
            width=1500,
            height=920,
            min_size=(1180, 720),
            text_select=True,
        )
        webview.start(gui="edgechromium", debug=False)
    finally:
        manager.stop()
    return 0


def run_qt_webengine_fallback(settings: AppSettings, reason: str = "") -> int:
    from PySide6.QtCore import QSize, Qt, QTimer, QUrl
    from PySide6.QtGui import QAction, QDesktopServices
    from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QMessageBox, QToolBar
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebEngineWidgets import QWebEngineView

    class ExternalLinkPage(QWebEnginePage):
        def acceptNavigationRequest(  # type: ignore[override]
            self,
            url: QUrl,
            navigation_type: QWebEnginePage.NavigationType,
            is_main_frame: bool,
        ) -> bool:
            if url.scheme() in {"http", "https"} and url.host() not in {"127.0.0.1", "localhost"}:
                QDesktopServices.openUrl(url)
                return False
            return super().acceptNavigationRequest(url, navigation_type, is_main_frame)

        def createWindow(self, window_type: QWebEnginePage.WebWindowType) -> QWebEnginePage:  # type: ignore[override]
            page = ExternalPopupPage(self.profile(), self)
            return page

    class ExternalPopupPage(QWebEnginePage):
        def __init__(self, profile: Any, parent: Any = None) -> None:
            super().__init__(profile, parent)
            self.urlChanged.connect(self._open_in_system_browser)

        def _open_in_system_browser(self, url: QUrl) -> None:
            if url.isValid():
                QDesktopServices.openUrl(url)
            self.deleteLater()

    class HubWebFallbackWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.manager = ApiProcessManager(settings)
            self.health_attempts = 0
            self.max_health_attempts = 90
            self.setWindowTitle("Assistente Orquestrador - Hub Web")
            self.resize(1500, 920)
            self.setMinimumSize(QSize(1180, 720))

            self.browser = QWebEngineView(self)
            self.browser.setPage(ExternalLinkPage(self.browser.page().profile(), self.browser))
            self.browser.loadStarted.connect(lambda: self.status_label.setText("Carregando interface..."))
            self.browser.loadFinished.connect(self._on_load_finished)
            self.setCentralWidget(self.browser)

            self.status_label = QLabel("Preparando Hub Web")
            self._build_toolbar()

            self.health_timer = QTimer(self)
            self.health_timer.setInterval(700)
            self.health_timer.timeout.connect(self._wait_for_api)
            QTimer.singleShot(0, self._ensure_api)

        def _build_toolbar(self) -> None:
            toolbar = QToolBar("Hub Web", self)
            toolbar.setMovable(False)
            toolbar.setFloatable(False)
            toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

            reload_action = QAction("Recarregar", self)
            reload_action.triggered.connect(self.browser.reload)
            toolbar.addAction(reload_action)

            home_action = QAction("Inicio", self)
            home_action.triggered.connect(lambda: self.browser.load(QUrl(self.manager.web_url)))
            toolbar.addAction(home_action)

            browser_action = QAction("Abrir no navegador", self)
            browser_action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(self.manager.web_url)))
            toolbar.addAction(browser_action)

            toolbar.addSeparator()
            toolbar.addWidget(self.status_label)

        def _ensure_api(self) -> None:
            if self.manager.is_ready():
                self._load_hub()
                return
            self.manager.start()
            self.status_label.setText("Iniciando API local...")
            self.health_attempts = 0
            self.health_timer.start()

        def _wait_for_api(self) -> None:
            self.health_attempts += 1
            if self.manager.is_ready():
                self.health_timer.stop()
                self._load_hub()
                return
            if self.health_attempts >= self.max_health_attempts:
                self.health_timer.stop()
                self.status_label.setText("API nao respondeu")
                QMessageBox.warning(
                    self,
                    "API local nao respondeu",
                    "Nao consegui abrir a API local em 127.0.0.1. "
                    "Verifique se a porta 8765 esta livre e tente novamente.",
                )

        def _load_hub(self) -> None:
            label = f"Conectado em {self.manager.web_url}"
            if reason:
                label = f"{label} | fallback Qt WebEngine"
            self.status_label.setText(label)
            self.browser.load(QUrl(self.manager.web_url))

        def _on_load_finished(self, ok: bool) -> None:
            if ok:
                self.status_label.setText(f"Hub Web pronto - {self.manager.web_url}")
                return
            self.status_label.setText("Falha ao carregar a interface")

        def closeEvent(self, event: Any) -> None:  # type: ignore[override]
            self.manager.stop()
            super().closeEvent(event)

    app = QApplication.instance() or QApplication(sys.argv)
    window = HubWebFallbackWindow()
    window.show()
    if reason:
        window.status_label.setText(f"WebView2 indisponivel: {reason}")
    app.exec()
    return 0


def main() -> None:
    settings = load_settings()
    try:
        raise SystemExit(run_webview2(settings))
    except Exception as exc:
        raise SystemExit(run_qt_webengine_fallback(settings, str(exc)))


if __name__ == "__main__":
    main()
