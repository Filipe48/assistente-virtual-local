from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

import requests
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QScrollArea,
    QSplitter,
    QSizePolicy,
    QStatusBar,
    QSlider,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


class EnterSendEdit(QPlainTextEdit):
    send_requested = Signal()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        key = Qt.Key(event.key())
        if key in {Qt.Key.Key_Return, Qt.Key.Key_Enter} and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            event.accept()
            self.send_requested.emit()
            return
        super().keyPressEvent(event)


class WorkerSignals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class ApiWorker(QRunnable):
    def __init__(self, fn, *args, **kwargs) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:  # pragma: no cover - UI error path
            self.signals.failed.emit(str(exc))
            return
        self.signals.finished.emit(result)


class HubApiClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8765") -> None:
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def health(self) -> dict:
        return self.session.get(self._url("/health"), timeout=2).json()

    def status(self) -> dict:
        return self.session.get(self._url("/status"), timeout=4).json()

    def enable_model(self) -> dict:
        return self.session.post(self._url("/model/enable"), timeout=8).json()

    def disable_model(self) -> dict:
        return self.session.post(self._url("/model/disable"), timeout=8).json()

    def performance_mode(self) -> dict:
        return self.session.get(self._url("/performance/mode"), timeout=4).json()

    def set_performance_mode(self, mode: str) -> dict:
        return self.session.post(self._url("/performance/mode"), json={"mode": mode}, timeout=120).json()

    def diagnostics_errors(self) -> dict:
        return self.session.get(self._url("/diagnostics/errors"), params={"limit": 100}, timeout=10).json()

    def diagnostics_log_error(self, source: str, message: str, context: dict | None = None) -> dict:
        return self.session.post(
            self._url("/diagnostics/errors"),
            json={"source": source, "message": message, "context": context or {}},
            timeout=0.7,
        ).json()

    def diagnostics_clear_errors(self, older_than_days: int | None = None) -> dict:
        params = {"older_than_days": older_than_days} if older_than_days is not None else None
        return self.session.delete(self._url("/diagnostics/errors"), params=params, timeout=10).json()

    def diagnostics_system(self) -> dict:
        return self.session.get(self._url("/diagnostics/system"), timeout=10).json()

    def personality(self) -> dict:
        return self.session.get(self._url("/personality"), timeout=8).json()

    def set_personality(self, active_style: str, custom_instructions: str = "") -> dict:
        return self.session.post(
            self._url("/personality"),
            json={"active_style": active_style, "custom_instructions": custom_instructions},
            timeout=20,
        ).json()

    def start_session(self, title: str = "Nova conversa") -> dict:
        return self.session.post(self._url("/session/start"), json={"title": title}, timeout=4).json()

    def list_sessions(self) -> list[dict]:
        return self.session.get(self._url("/session/list"), timeout=4).json()

    def get_session(self, session_id: str) -> dict:
        return self.session.get(self._url(f"/session/{session_id}"), timeout=4).json()

    def send_message(self, session_id: str | None, message: str) -> dict:
        return self.session.post(self._url("/chat/message"), json={"session_id": session_id, "message": message}, timeout=120).json()

    def submit_turn_feedback(
        self,
        session_id: str,
        turn_id: str,
        *,
        reaction: str,
        note_text: str = "",
        improved_answer_text: str = "",
    ) -> dict:
        return self.session.post(
            self._url(f"/session/{session_id}/turns/{turn_id}/feedback"),
            json={
                "reaction": reaction,
                "note_text": note_text,
                "improved_answer_text": improved_answer_text,
            },
            timeout=30,
        ).json()

    def knowledge_entries(self, query: str | None = None) -> dict:
        params = {"query": query} if query else None
        return self.session.get(self._url("/knowledge/entries"), params=params, timeout=20).json()

    def knowledge_refresh(self, entry_id: str) -> dict:
        return self.session.post(self._url(f"/knowledge/entries/{entry_id}/refresh"), timeout=120).json()

    def knowledge_delete(self, entry_id: str) -> dict:
        return self.session.delete(self._url(f"/knowledge/entries/{entry_id}"), timeout=30).json()

    def documents(self) -> dict:
        return self.session.get(self._url("/documents"), timeout=20).json()

    def upload_document(self, path: str) -> dict:
        with open(path, "rb") as file_handle:
            return self.session.post(
                self._url("/documents/upload"),
                files={"file": (Path(path).name, file_handle, "application/pdf")},
                timeout=120,
            ).json()

    def reindex_document(self, document_id: str) -> dict:
        return self.session.post(self._url(f"/documents/{document_id}/reindex"), timeout=120).json()

    def delete_document(self, document_id: str) -> dict:
        return self.session.delete(self._url(f"/documents/{document_id}"), timeout=30).json()

    def training_examples(self, query: str | None = None) -> dict:
        params = {"query": query} if query else None
        return self.session.get(self._url("/training/examples"), params=params, timeout=20).json()

    def training_add_example(self, payload: dict) -> dict:
        return self.session.post(self._url("/training/examples"), json=payload, timeout=20).json()

    def training_delete_example(self, example_id: str) -> dict:
        return self.session.delete(self._url(f"/training/examples/{example_id}"), timeout=20).json()

    def training_train_model(self) -> dict:
        return self.session.post(self._url("/training/model/train"), timeout=120).json()

    def training_status(self) -> dict:
        return self.session.get(self._url("/training/model/status"), timeout=20).json()

    def list_plugins(self) -> list[dict]:
        return self.session.get(self._url("/plugins"), timeout=4).json()

    def set_plugin_enabled(self, plugin_id: str, enabled: bool) -> dict:
        return self.session.post(self._url(f"/plugins/{plugin_id}/enable"), json={"enabled": enabled}, timeout=4).json()

    def explain(self, session_id: str | None, message: str) -> dict:
        return self.session.post(self._url("/orchestrator/explain"), json={"session_id": session_id, "message": message}, timeout=20).json()

    def music_status(self) -> dict:
        return self.session.get(self._url("/music/status"), timeout=8).json()

    def music_library(self, path: str | None = None) -> dict:
        params = {"path": path} if path else None
        return self.session.get(self._url("/music/library"), params=params, timeout=15).json()

    def music_command(self, command: str) -> dict:
        return self.session.post(self._url("/music/command"), json={"command": command}, timeout=120).json()

    def music_library_enqueue(self, path: str, *, play_now: bool = False) -> dict:
        return self.session.post(
            self._url("/music/library/enqueue"),
            json={"path": path, "play_now": play_now},
            timeout=60,
        ).json()

    def music_queue_remove(self, item_id: str) -> dict:
        return self.session.post(self._url("/music/queue/remove"), json={"item_id": item_id}, timeout=30).json()

    def music_queue_reorder(self, ordered_ids: list[str]) -> dict:
        return self.session.post(self._url("/music/queue/reorder"), json={"ordered_ids": ordered_ids}, timeout=30).json()

    def music_download_remove(self, job_id: str) -> dict:
        return self.session.post(self._url("/music/downloads/remove"), json={"job_id": job_id}, timeout=30).json()

    def music_download_clear(self) -> dict:
        return self.session.post(self._url("/music/downloads/clear"), timeout=30).json()

    def music_set_volume(self, percent: int) -> dict:
        return self.session.post(self._url("/music/volume"), json={"percent": percent}, timeout=30).json()

    def music_seek(self, position_ms: int) -> dict:
        return self.session.post(self._url("/music/seek"), json={"position_ms": position_ms}, timeout=30).json()


class ChatBubble(QFrame):
    def __init__(
        self,
        *,
        role: str,
        text: str,
        sources: list[dict] | None = None,
        turn_id: str = "",
        feedback: dict | None = None,
        cache_origin: str = "",
        feedback_handler: Callable[[str, str, str, str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.role = str(role or "assistant")
        self.text = str(text or "")
        self.turn_id = str(turn_id or "")
        self.feedback_handler = feedback_handler
        self.feedback_payload = dict(feedback or {})
        self.feedback_editor: QWidget | None = None
        self.feedback_note_input: QPlainTextEdit | None = None
        self.feedback_improved_input: QPlainTextEdit | None = None

        self.setObjectName("ChatBubble")
        self.setProperty("role", self.role)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content = QVBoxLayout()
        content.setContentsMargins(18, 16, 18, 16)
        content.setSpacing(12)
        self._bubble_content_layout = content
        outer.addLayout(content)

        header = QHBoxLayout()
        title = QLabel("Você" if self.role == "user" else "IA")
        title.setObjectName("BubbleTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.feedback_state_label = QLabel("")
        self.feedback_state_label.setObjectName("FeedbackState")
        header.addWidget(self.feedback_state_label)
        content.addLayout(header)

        body = QLabel(self.text or "Sem conteúdo.")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setObjectName("BubbleBody")
        content.addWidget(body)

        if self.role == "assistant" and cache_origin:
            origin = QLabel(self._cache_origin_label(cache_origin))
            origin.setObjectName("BubbleMeta")
            origin.setWordWrap(True)
            content.addWidget(origin)

        if sources:
            source_label = QLabel(self._build_sources_html(sources))
            source_label.setWordWrap(True)
            source_label.setOpenExternalLinks(True)
            source_label.setObjectName("BubbleMeta")
            content.addWidget(source_label)

        if self.role == "assistant":
            actions = QHBoxLayout()
            actions.setSpacing(8)
            self.btn_copy = QPushButton("Copiar")
            self.btn_like = QPushButton("Like")
            self.btn_dislike = QPushButton("Dislike")
            self.btn_copy.clicked.connect(self._copy_text)
            self.btn_like.clicked.connect(self._submit_like)
            self.btn_dislike.clicked.connect(self._toggle_dislike_editor)
            actions.addStretch(1)
            actions.addWidget(self.btn_copy)
            actions.addWidget(self.btn_like)
            actions.addWidget(self.btn_dislike)
            content.addLayout(actions)

        self.apply_feedback(self.feedback_payload)

    def _cache_origin_label(self, cache_origin: str) -> str:
        if cache_origin == "feedback_store":
            return "Resposta reaproveitada do feedback validado."
        if cache_origin == "stable_store":
            return "Resposta servida da memória compartilhada."
        if cache_origin == "memory_cache":
            return "Resposta servida do cache em memória."
        return "Resposta concluída."

    def _build_sources_html(self, sources: list[dict]) -> str:
        blocks: list[str] = []
        for source in sources:
            label = str(source.get("label") or "fonte")
            if source.get("document_title") and source.get("page"):
                label = f"{source.get('document_title')} | p. {source.get('page')}"
            snippet = str(source.get("snippet") or "").strip()
            url = str(source.get("url") or "").strip()
            if url:
                blocks.append(f"<div><b>Fonte:</b> <a href='{url}'>{label}</a><br>{snippet}</div>")
            else:
                blocks.append(f"<div><b>Fonte:</b> {label}<br>{snippet}</div>")
        return "".join(blocks)

    def _copy_text(self) -> None:
        QApplication.clipboard().setText(self.text)

    def _submit_like(self) -> None:
        if self.feedback_handler is None or not self.turn_id:
            return
        self.feedback_handler(self.turn_id, "like", "", "")

    def _toggle_dislike_editor(self) -> None:
        if not self.turn_id:
            return
        editor = self._ensure_feedback_editor()
        editor.setVisible(not editor.isVisible())

    def _submit_dislike(self) -> None:
        if self.feedback_handler is None or not self.turn_id:
            return
        editor = self._ensure_feedback_editor()
        if self.feedback_note_input is None or self.feedback_improved_input is None:
            return
        note_text = self.feedback_note_input.toPlainText().strip()
        improved_answer = self.feedback_improved_input.toPlainText().strip()
        self.feedback_handler(self.turn_id, "dislike", note_text, improved_answer)
        editor.setVisible(False)

    def _ensure_feedback_editor(self) -> QWidget:
        if self.feedback_editor is not None:
            return self.feedback_editor

        editor = QWidget(self)
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(0, 4, 0, 0)
        editor_layout.setSpacing(8)

        note_label = QLabel("Como essa resposta poderia ser melhorada?")
        note_label.setObjectName("FeedbackPrompt")
        editor_layout.addWidget(note_label)

        self.feedback_note_input = QPlainTextEdit()
        self.feedback_note_input.setFixedHeight(72)
        self.feedback_note_input.setPlaceholderText("Explique o erro, o que faltou ou como a resposta deveria ter sido construída.")
        self.feedback_note_input.setPlainText(str(self.feedback_payload.get("note_text") or ""))
        editor_layout.addWidget(self.feedback_note_input)

        improved_label = QLabel("Versão corrigida ou complemento (opcional)")
        improved_label.setObjectName("FeedbackPrompt")
        editor_layout.addWidget(improved_label)

        self.feedback_improved_input = QPlainTextEdit()
        self.feedback_improved_input.setFixedHeight(84)
        self.feedback_improved_input.setPlaceholderText("Se quiser, escreva aqui uma resposta melhor para servir como referência futura.")
        self.feedback_improved_input.setPlainText(str(self.feedback_payload.get("improved_answer_text") or ""))
        editor_layout.addWidget(self.feedback_improved_input)

        feedback_actions = QHBoxLayout()
        btn_feedback_cancel = QPushButton("Cancelar")
        btn_feedback_save = QPushButton("Enviar feedback")
        btn_feedback_cancel.clicked.connect(lambda: editor.setVisible(False))
        btn_feedback_save.clicked.connect(self._submit_dislike)
        feedback_actions.addStretch(1)
        feedback_actions.addWidget(btn_feedback_cancel)
        feedback_actions.addWidget(btn_feedback_save)
        editor_layout.addLayout(feedback_actions)

        editor.setVisible(False)
        self._bubble_content_layout.addWidget(editor)
        self.feedback_editor = editor
        return editor

    def apply_feedback(self, feedback: dict | None) -> None:
        payload = dict(feedback or {})
        self.feedback_payload = payload
        reaction = str(payload.get("reaction") or "").strip().lower()
        if self.role != "assistant":
            return

        if reaction == "like":
            self.feedback_state_label.setText("Referência aprovada")
            if self.feedback_editor is not None:
                self.feedback_editor.setVisible(False)
        elif reaction == "dislike":
            self.feedback_state_label.setText("Correção enviada")
            if self.feedback_note_input is not None:
                self.feedback_note_input.setPlainText(str(payload.get("note_text") or ""))
            if self.feedback_improved_input is not None:
                self.feedback_improved_input.setPlainText(str(payload.get("improved_answer_text") or ""))
            if self.feedback_editor is not None:
                self.feedback_editor.setVisible(False)
        else:
            self.feedback_state_label.setText("")
            if self.feedback_editor is not None:
                self.feedback_editor.setVisible(False)


class HubWindow(QMainWindow):
    def __init__(self, api_client: HubApiClient | None = None, *, auto_connect: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("Assistente Orquestrador")
        self.resize(1320, 860)

        self.api_client = api_client or HubApiClient()
        self.thread_pool = QThreadPool(self)
        self.current_session_id = ""
        self.api_process: subprocess.Popen | None = None
        self._ignore_plugin_changes = False
        self._music_queue_snapshot: list[dict] = []
        self._music_history_snapshot: list[dict] = []
        self._music_download_snapshot: list[dict] = []
        self._music_snapshot: dict = {}
        self._music_library_snapshot: dict = {}
        self._knowledge_entries_snapshot: list[dict] = []
        self._documents_snapshot: list[dict] = []
        self._training_examples_snapshot: list[dict] = []
        self._training_status_snapshot: dict = {}
        self._sessions_snapshot: list[dict] = []
        self._chat_bubbles: dict[str, ChatBubble] = {}
        self._inflight_requests: set[str] = set()
        self._loaded_tabs: set[int] = set()
        self._active_workers: dict[int, ApiWorker] = {}
        self._music_slider_sync = False
        self._active_performance_mode = "normal"

        self._build_ui()
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._poll_status_tick)
        self.music_poll_timer = QTimer(self)
        self.music_poll_timer.timeout.connect(self._poll_music_tick)
        if auto_connect:
            self._ensure_api()
            self.poll_timer.start(9000)
            self.music_poll_timer.start(5000)

    def _build_ui(self) -> None:
        self._apply_theme()
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setMinimumWidth(320)
        sidebar.setMaximumWidth(368)
        sidebar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(20, 22, 20, 20)
        sidebar_layout.setSpacing(16)

        brand_title = QLabel("Assistente Orquestrador")
        brand_title.setObjectName("SidebarBrandTitle")
        brand_title.setWordWrap(True)
        brand_subtitle = QLabel("Seu hub inteligente de conhecimento")
        brand_subtitle.setObjectName("SidebarBrandSubtitle")
        brand_subtitle.setWordWrap(True)
        sidebar_layout.addWidget(brand_title)
        sidebar_layout.addWidget(brand_subtitle)

        self.btn_new_session = QPushButton("Nova conversa")
        self.btn_new_session.clicked.connect(self.create_session)
        sidebar_layout.addWidget(self.btn_new_session)

        self.session_search_input = QLineEdit()
        self.session_search_input.setPlaceholderText("Buscar conversas...")
        self.session_search_input.textChanged.connect(self._render_sessions_list)
        sidebar_layout.addWidget(self.session_search_input)

        session_search_row = QHBoxLayout()
        self.btn_refresh_sessions = QPushButton("Atualizar")
        self.btn_refresh_sessions.clicked.connect(self.load_sessions)
        session_search_row.addWidget(self.btn_refresh_sessions)
        session_search_row.addStretch(1)
        sidebar_layout.addLayout(session_search_row)

        sessions_label = QLabel("SESSÕES")
        sessions_label.setObjectName("SidebarSectionLabel")
        sidebar_layout.addWidget(sessions_label)

        self.sessions_list = QListWidget()
        self.sessions_list.itemClicked.connect(self._on_session_selected)
        self.sessions_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.sessions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sidebar_layout.addWidget(self.sessions_list, 1)

        self.sidebar_feedback_label = QLabel("Feedback ativo: 0 referências")
        self.sidebar_feedback_label.setObjectName("SidebarMetaLabel")
        self.sidebar_feedback_label.setWordWrap(True)
        sidebar_layout.addWidget(self.sidebar_feedback_label)

        sidebar_footer = QLabel("Versão 1.0.0  •  Localhost")
        sidebar_footer.setObjectName("SidebarMetaLabel")
        sidebar_layout.addWidget(sidebar_footer)

        main_layout.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(18, 16, 18, 16)
        content_layout.setSpacing(14)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        self.nav_buttons: dict[int, QPushButton] = {}
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.tabs.currentChanged.connect(self._on_tab_changed)

        nav_specs = [
            ("Inicio", 0),
            ("Conversa", 1),
            ("Musica", 2),
            ("Memoria", 3),
            ("Documentos", 4),
            ("Treinamento", 5),
            ("Plugins", 6),
            ("Sistema", 7),
        ]
        for label, index in nav_specs:
            button = QPushButton(label)
            button.setCheckable(True)
            button.clicked.connect(lambda _, current_index=index: self.tabs.setCurrentIndex(current_index))
            self.nav_buttons[index] = button
            top_bar.addWidget(button)
        top_bar.addStretch(1)

        model_card = QFrame()
        model_card.setObjectName("TopModelCard")
        model_layout = QVBoxLayout(model_card)
        model_layout.setContentsMargins(18, 12, 18, 12)
        model_layout.setSpacing(4)
        model_caption = QLabel("Modelo ativo")
        model_caption.setObjectName("TopModelCaption")
        self.top_model_label = QLabel("Carregando...")
        self.top_model_label.setObjectName("TopModelLabel")
        self.top_model_label.setWordWrap(True)
        self.top_model_state_label = QLabel("Desconectado")
        self.top_model_state_label.setObjectName("TopModelState")
        model_layout.addWidget(model_caption)
        model_layout.addWidget(self.top_model_label)
        model_layout.addWidget(self.top_model_state_label)
        top_bar.addWidget(model_card)
        content_layout.addLayout(top_bar)

        self.home_tab = QWidget()
        self.chat_tab = QWidget()
        self.music_tab = QWidget()
        self.memory_tab = QWidget()
        self.documents_tab = QWidget()
        self.training_tab = QWidget()
        self.plugins_tab = QWidget()
        self.system_tab = QWidget()

        self.tabs.addTab(self.home_tab, "Inicio")
        self.tabs.addTab(self.chat_tab, "Conversa")
        self.tabs.addTab(self.music_tab, "Musica")
        self.tabs.addTab(self.memory_tab, "Memoria")
        self.tabs.addTab(self.documents_tab, "Documentos")
        self.tabs.addTab(self.training_tab, "Treinamento")
        self.tabs.addTab(self.plugins_tab, "Plugins")
        self.tabs.addTab(self.system_tab, "Sistema")

        self._build_home_tab()
        self._build_chat_tab()
        self._build_music_tab()
        self._build_memory_tab()
        self._build_documents_tab()
        self._build_training_tab()
        self._build_plugins_tab()
        self._build_system_tab()
        content_layout.addWidget(self.tabs, 1)
        main_layout.addWidget(content, 1)
        self._sync_nav_state(self.tabs.currentIndex())

    def _build_scroll_tab(
        self,
        tab: QWidget,
        *,
        margins: tuple[int, int, int, int] = (16, 16, 16, 16),
        spacing: int = 14,
    ) -> QVBoxLayout:
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        page = QWidget()
        scroll.setWidget(page)
        outer.addWidget(scroll)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(*margins)
        layout.setSpacing(spacing)
        return layout

    def _build_page_header(self, title: str, subtitle: str = "", badge: str = "") -> QWidget:
        card = QFrame()
        card.setObjectName("PanelCard")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        copy = QVBoxLayout()
        copy.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("PageTitle")
        copy.addWidget(title_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("PanelSubtitle")
            subtitle_label.setWordWrap(True)
            copy.addWidget(subtitle_label)
        layout.addLayout(copy, 1)

        if badge:
            badge_label = QLabel(badge)
            badge_label.setObjectName("SectionBadge")
            layout.addWidget(badge_label, 0, Qt.AlignmentFlag.AlignTop)
        return card

    def _build_home_tab(self) -> None:
        layout = self._build_scroll_tab(self.home_tab, margins=(8, 8, 8, 8), spacing=18)
        layout.addWidget(self._build_page_header("Inicio", "Visao geral do hub local, status da IA e atalhos de operacao."))

        summary = QFrame()
        summary.setObjectName("PanelCard")
        summary_layout = QFormLayout(summary)
        summary_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.api_status_label = QLabel("Verificando API...")
        self.model_status_label = QLabel("Verificando modelo...")
        self.performance_mode_label = QLabel("Modo: ...")
        self.session_status_label = QLabel("Sem sessao")
        self.home_feedback_label = QLabel("0 likes • 0 dislikes")
        summary_layout.addRow("API", self.api_status_label)
        summary_layout.addRow("Modelo", self.model_status_label)
        summary_layout.addRow("Desempenho", self.performance_mode_label)
        summary_layout.addRow("Sessao atual", self.session_status_label)
        summary_layout.addRow("Feedback", self.home_feedback_label)
        layout.addWidget(summary)

        actions = QFrame()
        actions.setObjectName("PanelCard")
        actions_layout = QGridLayout(actions)
        self.btn_enable_model = QPushButton("Ligar IA")
        self.btn_disable_model = QPushButton("Desligar IA")
        self.btn_toggle_light_mode = QPushButton("Ativar modo leve")
        self.btn_home_new_session = QPushButton("Nova sessao")
        self.btn_open_chat = QPushButton("Abrir conversa")
        self.btn_refresh_home = QPushButton("Recarregar status")
        actions_layout.addWidget(self.btn_enable_model, 0, 0)
        actions_layout.addWidget(self.btn_disable_model, 0, 1)
        actions_layout.addWidget(self.btn_toggle_light_mode, 1, 0, 1, 2)
        actions_layout.addWidget(self.btn_home_new_session, 2, 0)
        actions_layout.addWidget(self.btn_open_chat, 2, 1)
        actions_layout.addWidget(self.btn_refresh_home, 3, 0, 1, 2)
        layout.addWidget(actions)
        layout.addStretch(1)

        self.btn_enable_model.clicked.connect(lambda: self._run_api_call(self.api_client.enable_model, self._on_model_toggled))
        self.btn_disable_model.clicked.connect(lambda: self._run_api_call(self.api_client.disable_model, self._on_model_toggled))
        self.btn_toggle_light_mode.clicked.connect(self.toggle_performance_mode)
        self.btn_home_new_session.clicked.connect(self.create_session)
        self.btn_open_chat.clicked.connect(lambda: self.tabs.setCurrentWidget(self.chat_tab))
        self.btn_refresh_home.clicked.connect(self.refresh_all)

    def _build_chat_tab(self) -> None:
        layout = QVBoxLayout(self.chat_tab)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(14)

        header_card = QFrame()
        header_card.setObjectName("PanelCard")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(12)
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        self.chat_title_label = QLabel("Conversa")
        self.chat_title_label.setObjectName("PageTitle")
        self.chat_status_label = QLabel("Conectando...")
        self.chat_status_label.setObjectName("PanelSubtitle")
        title_block.addWidget(self.chat_title_label)
        title_block.addWidget(self.chat_status_label)
        header_layout.addLayout(title_block, 1)
        self.btn_clear_chat = QPushButton("Limpar painel")
        self.btn_clear_chat.clicked.connect(self._clear_chat_messages)
        header_layout.addWidget(self.btn_clear_chat)
        layout.addWidget(header_card)

        transcript_card = QFrame()
        transcript_card.setObjectName("PanelCard")
        transcript_layout = QVBoxLayout(transcript_card)
        transcript_layout.setContentsMargins(12, 12, 12, 12)
        transcript_layout.setSpacing(0)

        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.chat_messages_container = QWidget()
        self.chat_messages_layout = QVBoxLayout(self.chat_messages_container)
        self.chat_messages_layout.setContentsMargins(8, 8, 8, 8)
        self.chat_messages_layout.setSpacing(14)
        self.chat_messages_layout.addStretch(1)
        self.chat_scroll.setWidget(self.chat_messages_container)
        transcript_layout.addWidget(self.chat_scroll)
        layout.addWidget(transcript_card, 1)

        composer_card = QFrame()
        composer_card.setObjectName("PanelCard")
        composer_layout = QVBoxLayout(composer_card)
        composer_layout.setContentsMargins(18, 16, 18, 16)
        composer_layout.setSpacing(12)
        self.chat_input = EnterSendEdit()
        self.chat_input.setPlaceholderText("Escreva sua mensagem. Enter envia, Shift+Enter quebra linha.")
        self.chat_input.setMaximumBlockCount(200)
        self.chat_input.setFixedHeight(132)
        self.chat_input.send_requested.connect(self.send_message)
        composer_layout.addWidget(self.chat_input)
        controls = QHBoxLayout()
        self.btn_send = QPushButton("Enviar")
        self.btn_send.clicked.connect(self.send_message)
        controls.addWidget(self.btn_send)
        controls.addStretch(1)
        composer_layout.addLayout(controls)
        layout.addWidget(composer_card)

    def _build_plugins_tab(self) -> None:
        layout = self._build_scroll_tab(self.plugins_tab)

        header_layout = QHBoxLayout()
        title = QLabel("Plugins ativos no orquestrador")
        title.setObjectName("PageTitle")
        header_layout.addWidget(title)
        btn_refresh = QPushButton("Atualizar")
        btn_refresh.clicked.connect(self.load_plugins)
        header_layout.addWidget(btn_refresh)
        header_layout.addStretch(1)
        layout.addLayout(header_layout)

        plugins_card = QFrame()
        plugins_card.setObjectName("PanelCard")
        plugins_layout = QVBoxLayout(plugins_card)
        plugins_layout.setContentsMargins(16, 16, 16, 16)
        plugins_layout.setSpacing(12)

        self.plugins_table = QTableWidget(0, 5)
        self.plugins_table.setHorizontalHeaderLabels(["Ativo", "Plugin", "Tipo", "Seguranca", "Capacidades"])
        self.plugins_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.plugins_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.plugins_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.plugins_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.plugins_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.plugins_table.verticalHeader().setVisible(False)
        self.plugins_table.itemChanged.connect(self._on_plugin_item_changed)
        self.plugins_table.setMinimumHeight(420)
        plugins_layout.addWidget(self.plugins_table)
        layout.addWidget(plugins_card)
        layout.addStretch(1)

    def _build_music_tab(self) -> None:
        layout = self._build_scroll_tab(self.music_tab)
        layout.addWidget(self._build_page_header("Música", "Controles do player, fila, biblioteca local e atividade recente."))

        self.music_tabs = QTabWidget()
        layout.addWidget(self.music_tabs)

        control_tab = QWidget()
        control_layout = QVBoxLayout(control_tab)
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.setSpacing(12)

        summary_card = QFrame()
        summary_card.setObjectName("PanelCard")
        summary_layout = QFormLayout(summary_card)
        summary_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.music_plugin_status_label = QLabel("Carregando...")
        self.music_state_label = QLabel("-")
        self.music_track_label = QLabel("-")
        self.music_track_label.setWordWrap(True)
        self.music_volume_label = QLabel("-")
        self.music_backend_label = QLabel("-")
        self.music_output_label = QLabel("Padrao do sistema")
        summary_layout.addRow("Plugin", self.music_plugin_status_label)
        summary_layout.addRow("Estado", self.music_state_label)
        summary_layout.addRow("Faixa atual", self.music_track_label)
        summary_layout.addRow("Volume", self.music_volume_label)
        summary_layout.addRow("Backend", self.music_backend_label)
        summary_layout.addRow("Saida", self.music_output_label)
        control_layout.addWidget(summary_card)

        playback_card = QFrame()
        playback_card.setObjectName("PanelCard")
        playback_layout = QVBoxLayout(playback_card)
        playback_layout.setContentsMargins(16, 16, 16, 16)
        playback_layout.setSpacing(12)

        progress_row = QHBoxLayout()
        self.music_elapsed_label = QLabel("00:00")
        self.music_progress_slider = QSlider(Qt.Orientation.Horizontal)
        self.music_progress_slider.setEnabled(False)
        self.music_progress_slider.setRange(0, 1)
        self.music_progress_slider.sliderReleased.connect(self.seek_music_position)
        self.music_total_label = QLabel("00:00")
        progress_row.addWidget(self.music_elapsed_label)
        progress_row.addWidget(self.music_progress_slider, 1)
        progress_row.addWidget(self.music_total_label)
        self.btn_music_seek_apply = QPushButton("Ir para o ponto")
        self.btn_music_seek_apply.clicked.connect(self.seek_music_position)
        progress_row.addWidget(self.btn_music_seek_apply)
        playback_layout.addLayout(progress_row)

        volume_row = QHBoxLayout()
        volume_row.addWidget(QLabel("Volume"))
        self.music_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.music_volume_slider.setRange(0, 100)
        self.music_volume_slider.setValue(80)
        self.music_volume_slider.valueChanged.connect(self._on_music_volume_preview_changed)
        self.music_volume_slider.sliderReleased.connect(self.set_music_volume_from_slider)
        volume_row.addWidget(self.music_volume_slider, 1)
        self.music_volume_value_label = QLabel("80%")
        volume_row.addWidget(self.music_volume_value_label)
        playback_layout.addLayout(volume_row)
        control_layout.addWidget(playback_card)

        transport_card = QFrame()
        transport_card.setObjectName("PanelCard")
        transport_layout = QVBoxLayout(transport_card)
        transport_layout.setContentsMargins(16, 16, 16, 16)
        transport_layout.setSpacing(12)

        transport_controls = QGridLayout()
        transport_controls.setHorizontalSpacing(12)
        transport_controls.setVerticalSpacing(12)
        transport_buttons = [
            ("Voltar", "voltar", 0, 0),
            ("Pular", "pular", 0, 1),
            ("Pausar", "pausar", 0, 2),
            ("Continuar", "continuar", 0, 3),
            ("Parar", "parar", 1, 0),
            ("Salvar", "salvar musica atual", 1, 1),
            ("Parecida", "buscar parecida", 1, 2),
            ("Fila", "fila", 1, 3),
        ]
        for label, command, row, column in transport_buttons:
            button = QPushButton(label)
            button.clicked.connect(lambda _, cmd=command: self.send_music_command(cmd))
            transport_controls.addWidget(button, row, column)
        transport_layout.addLayout(transport_controls)

        auto_controls = QHBoxLayout()
        self.btn_music_auto_yes = QPushButton("Sim")
        self.btn_music_auto_no = QPushButton("Nao")
        self.btn_music_auto_yes.clicked.connect(lambda: self.send_music_command("sim"))
        self.btn_music_auto_no.clicked.connect(lambda: self.send_music_command("nao"))
        auto_controls.addWidget(QLabel("Modo automatico"))
        auto_controls.addWidget(self.btn_music_auto_yes)
        auto_controls.addWidget(self.btn_music_auto_no)
        auto_controls.addStretch(1)
        transport_layout.addLayout(auto_controls)
        control_layout.addWidget(transport_card)

        command_card = QFrame()
        command_card.setObjectName("PanelCard")
        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(16, 16, 16, 16)
        command_layout.setSpacing(10)
        self.music_message = QLabel("Comandos de musica aguardando plugin ativo.")
        self.music_message.setWordWrap(True)
        command_layout.addWidget(self.music_message)
        command_row = QHBoxLayout()
        self.music_command_input = QLineEdit()
        self.music_command_input.setPlaceholderText("Ex.: tocar legiao urbana tempo perdido")
        self.btn_music_send = QPushButton("Executar")
        self.btn_music_send.clicked.connect(self.send_music_command)
        command_row.addWidget(self.music_command_input, 1)
        command_row.addWidget(self.btn_music_send)
        command_layout.addLayout(command_row)
        control_layout.addWidget(command_card)
        control_layout.addStretch(1)
        self.music_tabs.addTab(control_tab, "Controle")

        queue_tab = QWidget()
        queue_layout = QVBoxLayout(queue_tab)
        queue_layout.setContentsMargins(0, 0, 0, 0)
        queue_layout.setSpacing(12)
        queue_card = QFrame()
        queue_card.setObjectName("PanelCard")
        queue_card_layout = QVBoxLayout(queue_card)
        queue_card_layout.setContentsMargins(16, 16, 16, 16)
        queue_card_layout.setSpacing(12)
        queue_controls = QHBoxLayout()
        self.btn_music_queue_up = QPushButton("Subir")
        self.btn_music_queue_down = QPushButton("Descer")
        self.btn_music_queue_remove = QPushButton("Remover")
        self.btn_music_queue_refresh = QPushButton("Atualizar fila")
        self.btn_music_queue_up.clicked.connect(lambda: self.move_music_queue_item(-1))
        self.btn_music_queue_down.clicked.connect(lambda: self.move_music_queue_item(1))
        self.btn_music_queue_remove.clicked.connect(self.remove_selected_music_queue_item)
        self.btn_music_queue_refresh.clicked.connect(self.refresh_music_status)
        queue_controls.addWidget(self.btn_music_queue_up)
        queue_controls.addWidget(self.btn_music_queue_down)
        queue_controls.addWidget(self.btn_music_queue_remove)
        queue_controls.addWidget(self.btn_music_queue_refresh)
        queue_controls.addStretch(1)
        queue_card_layout.addLayout(queue_controls)
        self.music_queue_list = QListWidget()
        self.music_queue_list.setMinimumHeight(360)
        queue_card_layout.addWidget(self.music_queue_list)
        queue_layout.addWidget(queue_card)
        self.music_tabs.addTab(queue_tab, "Fila")

        library_tab = QWidget()
        library_layout = QVBoxLayout(library_tab)
        library_layout.setContentsMargins(0, 0, 0, 0)
        library_layout.setSpacing(12)
        library_card = QFrame()
        library_card.setObjectName("PanelCard")
        library_card_layout = QVBoxLayout(library_card)
        library_card_layout.setContentsMargins(16, 16, 16, 16)
        library_card_layout.setSpacing(12)

        self.music_library_path_input = QLineEdit()
        self.music_library_path_input.setPlaceholderText(r"Ex.: C:\Users\SeuUsuario\Music ou use um dos atalhos abaixo")
        library_card_layout.addWidget(self.music_library_path_input)

        library_controls = QHBoxLayout()
        self.btn_music_library_open = QPushButton("Abrir caminho")
        self.btn_music_library_up = QPushButton("Subir")
        self.btn_music_library_refresh = QPushButton("Atualizar")
        self.btn_music_library_open.clicked.connect(self.open_music_library_path)
        self.btn_music_library_up.clicked.connect(self.open_music_library_parent)
        self.btn_music_library_refresh.clicked.connect(self.refresh_music_library)
        library_controls.addWidget(self.btn_music_library_open)
        library_controls.addWidget(self.btn_music_library_up)
        library_controls.addWidget(self.btn_music_library_refresh)
        library_controls.addStretch(1)
        library_card_layout.addLayout(library_controls)

        self.music_library_roots_widget = QWidget()
        self.music_library_roots_layout = QHBoxLayout(self.music_library_roots_widget)
        self.music_library_roots_layout.setContentsMargins(0, 0, 0, 0)
        self.music_library_roots_layout.setSpacing(8)
        library_card_layout.addWidget(self.music_library_roots_widget)

        library_actions = QHBoxLayout()
        self.btn_music_library_open_selected = QPushButton("Abrir selecionado")
        self.btn_music_library_queue_selected = QPushButton("Adicionar a fila")
        self.btn_music_library_play_selected = QPushButton("Tocar agora")
        self.btn_music_library_open_selected.clicked.connect(self.open_selected_music_library_item)
        self.btn_music_library_queue_selected.clicked.connect(lambda: self.enqueue_selected_music_library_item(False))
        self.btn_music_library_play_selected.clicked.connect(lambda: self.enqueue_selected_music_library_item(True))
        library_actions.addWidget(self.btn_music_library_open_selected)
        library_actions.addWidget(self.btn_music_library_queue_selected)
        library_actions.addWidget(self.btn_music_library_play_selected)
        library_actions.addStretch(1)
        library_card_layout.addLayout(library_actions)

        self.music_library_list = QListWidget()
        self.music_library_list.setMinimumHeight(360)
        self.music_library_list.currentItemChanged.connect(self._update_music_library_action_state)
        self.music_library_list.itemDoubleClicked.connect(lambda _: self.open_selected_music_library_item())
        library_card_layout.addWidget(self.music_library_list)
        library_layout.addWidget(library_card)
        self.music_tabs.addTab(library_tab, "Biblioteca")

        activity_tab = QWidget()
        activity_layout = QVBoxLayout(activity_tab)
        activity_layout.setContentsMargins(0, 0, 0, 0)
        activity_layout.setSpacing(12)
        activity_splitter = QSplitter(Qt.Orientation.Vertical)
        activity_splitter.setChildrenCollapsible(False)

        history_card = QFrame()
        history_card.setObjectName("PanelCard")
        history_card_layout = QVBoxLayout(history_card)
        history_card_layout.setContentsMargins(16, 16, 16, 16)
        history_card_layout.setSpacing(10)
        history_card_layout.addWidget(QLabel("Historico"))
        self.music_history_list = QListWidget()
        history_card_layout.addWidget(self.music_history_list)
        activity_splitter.addWidget(history_card)

        downloads_card = QFrame()
        downloads_card.setObjectName("PanelCard")
        downloads_card_layout = QVBoxLayout(downloads_card)
        downloads_card_layout.setContentsMargins(16, 16, 16, 16)
        downloads_card_layout.setSpacing(10)
        downloads_controls = QHBoxLayout()
        self.btn_music_download_remove = QPushButton("Remover download")
        self.btn_music_download_clear = QPushButton("Limpar pendentes")
        self.btn_music_download_remove.clicked.connect(self.remove_selected_music_download)
        self.btn_music_download_clear.clicked.connect(self.clear_music_downloads)
        downloads_controls.addWidget(self.btn_music_download_remove)
        downloads_controls.addWidget(self.btn_music_download_clear)
        downloads_controls.addStretch(1)
        downloads_card_layout.addLayout(downloads_controls)
        self.music_downloads_list = QListWidget()
        downloads_card_layout.addWidget(self.music_downloads_list)
        activity_splitter.addWidget(downloads_card)

        activity_splitter.setSizes([260, 260])
        activity_layout.addWidget(activity_splitter)
        self.music_tabs.addTab(activity_tab, "Atividade")

        self.btn_music_seek_apply.setEnabled(False)
        self.btn_music_library_up.setEnabled(False)
        self._update_music_library_action_state()
        layout.addStretch(1)

    def _build_memory_tab(self) -> None:
        layout = self._build_scroll_tab(self.memory_tab)
        layout.addWidget(self._build_page_header("Memoria", "Consulta e gerenciamento da memoria compartilhada persistente.", "Respostas estaveis"))

        search_card = QFrame()
        search_card.setObjectName("PanelCard")
        search_layout = QVBoxLayout(search_card)
        search_layout.setContentsMargins(16, 16, 16, 16)
        search_layout.setSpacing(12)

        summary_row = QHBoxLayout()
        self.memory_count_label = QLabel("0 entradas")
        self.memory_count_label.setObjectName("SectionBadge")
        summary_row.addWidget(self.memory_count_label)
        summary_row.addStretch(1)
        search_layout.addLayout(summary_row)

        self.memory_search_input = QLineEdit()
        self.memory_search_input.setPlaceholderText("Ex.: Pagani Utopia ou RAM")
        self.memory_search_input.returnPressed.connect(self.search_knowledge_entries)
        search_layout.addWidget(self.memory_search_input)

        search_row = QHBoxLayout()
        self.btn_memory_search = QPushButton("Buscar")
        self.btn_memory_refresh = QPushButton("Atualizar lista")
        self.btn_memory_search.clicked.connect(self.search_knowledge_entries)
        self.btn_memory_refresh.clicked.connect(lambda: self.load_knowledge_entries(self.memory_search_input.text().strip() or None))
        search_row.addWidget(self.btn_memory_search)
        search_row.addWidget(self.btn_memory_refresh)
        search_row.addStretch(1)
        search_layout.addLayout(search_row)

        actions = QHBoxLayout()
        self.btn_memory_refresh_entry = QPushButton("Atualizar entrada")
        self.btn_memory_delete_entry = QPushButton("Remover entrada")
        self.btn_memory_refresh_entry.clicked.connect(self.refresh_selected_knowledge_entry)
        self.btn_memory_delete_entry.clicked.connect(self.delete_selected_knowledge_entry)
        actions.addWidget(self.btn_memory_refresh_entry)
        actions.addWidget(self.btn_memory_delete_entry)
        actions.addStretch(1)
        search_layout.addLayout(actions)
        layout.addWidget(search_card)

        browser_card = QFrame()
        browser_card.setObjectName("PanelCard")
        browser_layout = QVBoxLayout(browser_card)
        browser_layout.setContentsMargins(16, 16, 16, 16)
        browser_layout.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.memory_list = QListWidget()
        self.memory_list.currentItemChanged.connect(self._on_knowledge_entry_selected)
        self.memory_detail = QTextBrowser()
        self.memory_detail.setPlaceholderText("Selecione uma entrada para ver detalhes.")
        splitter.addWidget(self.memory_list)
        splitter.addWidget(self.memory_detail)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([430, 730])
        splitter.setMinimumHeight(440)
        browser_layout.addWidget(splitter)
        layout.addWidget(browser_card)
        layout.addStretch(1)

        self.btn_memory_refresh_entry.setEnabled(False)
        self.btn_memory_delete_entry.setEnabled(False)

    def _build_documents_tab(self) -> None:
        layout = self._build_scroll_tab(self.documents_tab)
        layout.addWidget(self._build_page_header("Documentos", "Biblioteca local de PDFs e painel de consulta por documento.", "PDF library"))

        controls_card = QFrame()
        controls_card.setObjectName("PanelCard")
        controls_layout = QVBoxLayout(controls_card)
        controls_layout.setContentsMargins(16, 16, 16, 16)
        controls_layout.setSpacing(12)

        header = QHBoxLayout()
        self.documents_count_label = QLabel("0 PDFs")
        self.documents_count_label.setObjectName("SectionBadge")
        header.addWidget(self.documents_count_label)
        header.addStretch(1)
        controls_layout.addLayout(header)

        controls = QGridLayout()
        controls.setHorizontalSpacing(10)
        controls.setVerticalSpacing(10)
        self.btn_documents_upload = QPushButton("Importar PDF")
        self.btn_documents_refresh = QPushButton("Atualizar")
        self.btn_documents_reindex = QPushButton("Reindexar")
        self.btn_documents_delete = QPushButton("Remover")
        self.btn_documents_ask = QPushButton("Perguntar sobre selecionado")
        self.btn_documents_upload.clicked.connect(self.upload_document)
        self.btn_documents_refresh.clicked.connect(self.load_documents)
        self.btn_documents_reindex.clicked.connect(self.reindex_selected_document)
        self.btn_documents_delete.clicked.connect(self.delete_selected_document)
        self.btn_documents_ask.clicked.connect(self.ask_about_selected_document)
        controls.addWidget(self.btn_documents_upload, 0, 0)
        controls.addWidget(self.btn_documents_refresh, 0, 1)
        controls.addWidget(self.btn_documents_reindex, 1, 0)
        controls.addWidget(self.btn_documents_delete, 1, 1)
        controls.addWidget(self.btn_documents_ask, 0, 2, 2, 1)
        controls.setColumnStretch(3, 1)
        controls_layout.addLayout(controls)
        layout.addWidget(controls_card)

        browser_card = QFrame()
        browser_card.setObjectName("PanelCard")
        browser_layout = QVBoxLayout(browser_card)
        browser_layout.setContentsMargins(16, 16, 16, 16)
        browser_layout.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.documents_list = QListWidget()
        self.documents_list.currentItemChanged.connect(self._on_document_selected)
        self.documents_detail = QTextBrowser()
        self.documents_detail.setPlaceholderText("Selecione um PDF para ver detalhes.")
        splitter.addWidget(self.documents_list)
        splitter.addWidget(self.documents_detail)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([430, 730])
        splitter.setMinimumHeight(440)
        browser_layout.addWidget(splitter)
        layout.addWidget(browser_card)
        layout.addStretch(1)

        self.btn_documents_reindex.setEnabled(False)
        self.btn_documents_delete.setEnabled(False)
        self.btn_documents_ask.setEnabled(False)

    def _build_training_tab(self) -> None:
        layout = self._build_scroll_tab(self.training_tab)
        layout.addWidget(self._build_page_header("Treinamento", "Exemplos curados para o roteador auxiliar e melhoria do comportamento da IA."))

        header_row = QHBoxLayout()
        self.training_count_label = QLabel("0 exemplos")
        self.training_count_label.setObjectName("SectionBadge")
        header_row.addWidget(self.training_count_label)
        header_row.addStretch(1)
        layout.addLayout(header_row)

        self.training_tabs = QTabWidget()
        layout.addWidget(self.training_tabs)

        overview_tab = QWidget()
        overview_layout = QVBoxLayout(overview_tab)
        overview_layout.setContentsMargins(0, 0, 0, 0)
        overview_layout.setSpacing(12)
        status_card = QFrame()
        status_card.setObjectName("PanelCard")
        status_card_layout = QVBoxLayout(status_card)
        status_card_layout.setContentsMargins(16, 16, 16, 16)
        status_card_layout.setSpacing(12)
        self.training_status_detail = QTextBrowser()
        self.training_status_detail.setMinimumHeight(180)
        self.training_status_detail.setPlaceholderText("Status do roteador auxiliar.")
        status_card_layout.addWidget(self.training_status_detail)
        status_actions = QHBoxLayout()
        self.btn_training_train = QPushButton("Treinar roteador")
        self.btn_training_refresh = QPushButton("Atualizar")
        self.btn_training_train.clicked.connect(self.train_auxiliary_router)
        self.btn_training_refresh.clicked.connect(self.refresh_training)
        status_actions.addWidget(self.btn_training_train)
        status_actions.addWidget(self.btn_training_refresh)
        status_actions.addStretch(1)
        status_card_layout.addLayout(status_actions)
        overview_layout.addWidget(status_card)
        overview_layout.addStretch(1)
        self.training_tabs.addTab(overview_tab, "Visao geral")

        editor_tab = QWidget()
        editor_layout = QVBoxLayout(editor_tab)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(12)
        form_card = QFrame()
        form_card.setObjectName("PanelCard")
        form_card_layout = QVBoxLayout(form_card)
        form_card_layout.setContentsMargins(16, 16, 16, 16)
        form_card_layout.setSpacing(14)

        form_grid = QGridLayout()
        form_grid.setHorizontalSpacing(12)
        form_grid.setVerticalSpacing(12)
        self.training_query_input = QPlainTextEdit()
        self.training_query_input.setMinimumHeight(110)
        self.training_query_input.setPlaceholderText("Pergunta exemplo")
        self.training_answer_input = QPlainTextEdit()
        self.training_answer_input.setMinimumHeight(110)
        self.training_answer_input.setPlaceholderText("Resposta ideal opcional")
        self.training_action_input = QComboBox()
        self.training_action_input.addItems(["direct_answer", "gather_evidence", "ask_clarification", "refuse"])
        self.training_status_input = QComboBox()
        self.training_status_input.addItems(["curated", "draft", "rejected"])
        self.training_plugins_input = QLineEdit()
        self.training_plugins_input.setPlaceholderText("web_search, document_library")
        self.training_flags_input = QLineEdit()
        self.training_flags_input.setPlaceholderText("produto_atual, documento, temporal")
        self.training_style_tags_input = QLineEdit()
        self.training_style_tags_input.setPlaceholderText("natural, objetivo, cuidadoso")
        self.training_quality_tags_input = QLineEdit()
        self.training_quality_tags_input.setPlaceholderText("raciocinio_cuidadoso, resposta_boa")

        form_grid.addWidget(QLabel("Pergunta"), 0, 0)
        form_grid.addWidget(QLabel("Resposta ideal"), 0, 1)
        form_grid.addWidget(self.training_query_input, 1, 0)
        form_grid.addWidget(self.training_answer_input, 1, 1)
        form_grid.addWidget(QLabel("Acao esperada"), 2, 0)
        form_grid.addWidget(QLabel("Status"), 2, 1)
        form_grid.addWidget(self.training_action_input, 3, 0)
        form_grid.addWidget(self.training_status_input, 3, 1)
        form_grid.addWidget(QLabel("Plugins"), 4, 0)
        form_grid.addWidget(QLabel("Flags"), 4, 1)
        form_grid.addWidget(self.training_plugins_input, 5, 0)
        form_grid.addWidget(self.training_flags_input, 5, 1)
        form_grid.addWidget(QLabel("Estilo"), 6, 0)
        form_grid.addWidget(QLabel("Qualidade"), 6, 1)
        form_grid.addWidget(self.training_style_tags_input, 7, 0)
        form_grid.addWidget(self.training_quality_tags_input, 7, 1)
        form_card_layout.addLayout(form_grid)

        editor_actions = QHBoxLayout()
        self.btn_training_save = QPushButton("Salvar exemplo")
        self.btn_training_save.clicked.connect(self.save_training_example)
        editor_actions.addWidget(self.btn_training_save)
        editor_actions.addStretch(1)
        form_card_layout.addLayout(editor_actions)
        editor_layout.addWidget(form_card)
        editor_layout.addStretch(1)
        self.training_tabs.addTab(editor_tab, "Novo exemplo")

        manage_tab = QWidget()
        manage_layout = QVBoxLayout(manage_tab)
        manage_layout.setContentsMargins(0, 0, 0, 0)
        manage_layout.setSpacing(12)

        manage_controls_card = QFrame()
        manage_controls_card.setObjectName("PanelCard")
        manage_controls_layout = QVBoxLayout(manage_controls_card)
        manage_controls_layout.setContentsMargins(16, 16, 16, 16)
        manage_controls_layout.setSpacing(12)
        self.training_search_input = QLineEdit()
        self.training_search_input.setPlaceholderText("Buscar exemplos")
        self.training_search_input.returnPressed.connect(self.search_training_examples)
        manage_controls_layout.addWidget(self.training_search_input)
        manage_search_row = QHBoxLayout()
        self.btn_training_search = QPushButton("Buscar")
        self.btn_training_delete = QPushButton("Remover exemplo")
        self.btn_training_search.clicked.connect(self.search_training_examples)
        self.btn_training_delete.clicked.connect(self.delete_selected_training_example)
        manage_search_row.addWidget(self.btn_training_search)
        manage_search_row.addWidget(self.btn_training_delete)
        manage_search_row.addStretch(1)
        manage_controls_layout.addLayout(manage_search_row)
        manage_layout.addWidget(manage_controls_card)

        manage_browser_card = QFrame()
        manage_browser_card.setObjectName("PanelCard")
        manage_browser_layout = QVBoxLayout(manage_browser_card)
        manage_browser_layout.setContentsMargins(16, 16, 16, 16)
        manage_browser_layout.setSpacing(12)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.training_list = QListWidget()
        self.training_list.currentItemChanged.connect(self._on_training_example_selected)
        self.training_detail = QTextBrowser()
        self.training_detail.setPlaceholderText("Selecione um exemplo para ver detalhes.")
        splitter.addWidget(self.training_list)
        splitter.addWidget(self.training_detail)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([430, 730])
        splitter.setMinimumHeight(460)
        manage_browser_layout.addWidget(splitter)
        manage_layout.addWidget(manage_browser_card)
        self.training_tabs.addTab(manage_tab, "Exemplos")
        self.btn_training_delete.setEnabled(False)
        layout.addStretch(1)

    def _build_system_tab(self) -> None:
        layout = self._build_scroll_tab(self.system_tab)
        layout.addWidget(self._build_page_header("Sistema", "Status bruto da API, modelo ativo e ferramentas de diagnostico."))

        self.system_tabs = QTabWidget()
        layout.addWidget(self.system_tabs)

        status_tab = QWidget()
        status_layout = QVBoxLayout(status_tab)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(12)
        status_card = QFrame()
        status_card.setObjectName("PanelCard")
        status_card_layout = QVBoxLayout(status_card)
        status_card_layout.setContentsMargins(16, 16, 16, 16)
        status_card_layout.setSpacing(12)
        self.system_status = QTextBrowser()
        self.system_status.setMinimumHeight(420)
        self.system_status.setPlaceholderText("Status bruto da API e do provider.")
        status_card_layout.addWidget(self.system_status)
        status_layout.addWidget(status_card)
        self.system_tabs.addTab(status_tab, "Status")

        personality_tab = QWidget()
        personality_layout = QVBoxLayout(personality_tab)
        personality_layout.setContentsMargins(0, 0, 0, 0)
        personality_layout.setSpacing(12)
        personality_card = QFrame()
        personality_card.setObjectName("PanelCard")
        personality_card_layout = QVBoxLayout(personality_card)
        personality_card_layout.setContentsMargins(16, 16, 16, 16)
        personality_card_layout.setSpacing(12)
        personality_title = QLabel("Estilo de resposta")
        personality_title.setObjectName("PanelSubtitle")
        personality_card_layout.addWidget(personality_title)
        personality_form = QFormLayout()
        self.personality_style_input = QComboBox()
        self.personality_custom_input = QPlainTextEdit()
        self.personality_custom_input.setMinimumHeight(110)
        self.personality_custom_input.setPlaceholderText(
            "Ex.: use humor leve, tire onda de leve comigo, seja sarcastico sem ser ofensivo, avise quando estiver inferindo."
        )
        personality_form.addRow("Perfil", self.personality_style_input)
        personality_form.addRow("Instrucoes", self.personality_custom_input)
        personality_card_layout.addLayout(personality_form)
        personality_actions = QHBoxLayout()
        self.btn_personality_save = QPushButton("Salvar estilo")
        self.btn_personality_refresh = QPushButton("Atualizar")
        self.btn_personality_save.clicked.connect(self.save_personality)
        self.btn_personality_refresh.clicked.connect(self.refresh_personality)
        personality_actions.addWidget(self.btn_personality_save)
        personality_actions.addWidget(self.btn_personality_refresh)
        personality_actions.addStretch(1)
        personality_card_layout.addLayout(personality_actions)
        self.personality_detail = QTextBrowser()
        self.personality_detail.setMinimumHeight(180)
        self.personality_detail.setPlaceholderText("Perfis disponiveis.")
        personality_card_layout.addWidget(self.personality_detail)
        personality_layout.addWidget(personality_card)
        self.system_tabs.addTab(personality_tab, "Personalidade")

        monitor_tab = QWidget()
        monitor_layout = QVBoxLayout(monitor_tab)
        monitor_layout.setContentsMargins(0, 0, 0, 0)
        monitor_layout.setSpacing(12)
        monitor_card = QFrame()
        monitor_card.setObjectName("PanelCard")
        monitor_card_layout = QVBoxLayout(monitor_card)
        monitor_card_layout.setContentsMargins(16, 16, 16, 16)
        monitor_card_layout.setSpacing(12)
        self.system_monitor_output = QTextBrowser()
        self.system_monitor_output.setMinimumHeight(360)
        self.system_monitor_output.setPlaceholderText("Uso de CPU, GPU, RAM, SSD, temperatura e internet.")
        monitor_card_layout.addWidget(self.system_monitor_output)
        self.btn_system_monitor_refresh = QPushButton("Atualizar monitor")
        self.btn_system_monitor_refresh.clicked.connect(self.refresh_system_monitor)
        monitor_card_layout.addWidget(self.btn_system_monitor_refresh, alignment=Qt.AlignmentFlag.AlignRight)
        monitor_layout.addWidget(monitor_card)
        self.system_tabs.addTab(monitor_tab, "Monitor")

        errors_tab = QWidget()
        errors_layout = QVBoxLayout(errors_tab)
        errors_layout.setContentsMargins(0, 0, 0, 0)
        errors_layout.setSpacing(12)
        errors_card = QFrame()
        errors_card.setObjectName("PanelCard")
        errors_card_layout = QVBoxLayout(errors_card)
        errors_card_layout.setContentsMargins(16, 16, 16, 16)
        errors_card_layout.setSpacing(12)
        self.system_errors_output = QTextBrowser()
        self.system_errors_output.setMinimumHeight(360)
        self.system_errors_output.setPlaceholderText("Historico de erros capturados.")
        errors_card_layout.addWidget(self.system_errors_output)
        errors_actions = QHBoxLayout()
        self.btn_system_errors_refresh = QPushButton("Atualizar erros")
        self.btn_system_errors_old_clear = QPushButton("Apagar antigos")
        self.btn_system_errors_clear = QPushButton("Limpar tudo")
        self.btn_system_errors_refresh.clicked.connect(self.refresh_error_history)
        self.btn_system_errors_old_clear.clicked.connect(lambda: self.clear_error_history(7))
        self.btn_system_errors_clear.clicked.connect(lambda: self.clear_error_history(None))
        errors_actions.addWidget(self.btn_system_errors_refresh)
        errors_actions.addWidget(self.btn_system_errors_old_clear)
        errors_actions.addWidget(self.btn_system_errors_clear)
        errors_actions.addStretch(1)
        errors_card_layout.addLayout(errors_actions)
        errors_layout.addWidget(errors_card)
        self.system_tabs.addTab(errors_tab, "Erros")

        explain_tab = QWidget()
        explain_layout = QVBoxLayout(explain_tab)
        explain_layout.setContentsMargins(0, 0, 0, 0)
        explain_layout.setSpacing(12)
        explain_card = QFrame()
        explain_card.setObjectName("PanelCard")
        explain_card_layout = QVBoxLayout(explain_card)
        explain_card_layout.setContentsMargins(16, 16, 16, 16)
        explain_card_layout.setSpacing(12)
        explain_title = QLabel("Explicar plano do orquestrador")
        explain_title.setObjectName("PanelSubtitle")
        explain_card_layout.addWidget(explain_title)
        self.explain_input = QLineEdit()
        self.explain_input.setPlaceholderText("Ex.: pesquise o preco do dolar hoje")
        self.btn_explain = QPushButton("Explicar")
        self.btn_explain.clicked.connect(self.explain_message)
        explain_controls = QHBoxLayout()
        explain_controls.addWidget(self.explain_input, 1)
        explain_controls.addWidget(self.btn_explain)
        explain_card_layout.addLayout(explain_controls)
        self.explain_output = QTextBrowser()
        self.explain_output.setMinimumHeight(300)
        explain_card_layout.addWidget(self.explain_output)
        explain_layout.addWidget(explain_card)
        self.system_tabs.addTab(explain_tab, "Diagnostico")
        layout.addStretch(1)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #090d16;
                color: #f1f5f9;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", sans-serif;
                font-size: 14px;
            }
            QFrame#Sidebar {
                background: #0d1322;
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }
            QLabel#SidebarBrandTitle {
                font-size: 24px;
                font-weight: 700;
                color: #ffffff;
                letter-spacing: -0.5px;
            }
            QLabel#SidebarBrandSubtitle, QLabel#SidebarMetaLabel, QLabel#PanelSubtitle, QLabel#BubbleMeta {
                color: #94a3b8;
                font-size: 13px;
            }
            QLabel#SidebarSectionLabel {
                color: #818cf8;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#PageTitle {
                font-size: 22px;
                font-weight: 700;
                color: #ffffff;
                letter-spacing: -0.3px;
            }
            QLabel#SectionBadge {
                background: rgba(99, 102, 241, 0.15);
                color: #818cf8;
                border: 1px solid rgba(99, 102, 241, 0.3);
                border-radius: 12px;
                padding: 4px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QLabel#TopModelCaption {
                color: #64748b;
                font-size: 11px;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }
            QLabel#TopModelLabel {
                font-size: 15px;
                font-weight: 700;
                color: #ffffff;
            }
            QLabel#TopModelState {
                color: #34d399;
                font-size: 13px;
                font-weight: 600;
            }
            QLabel#BubbleTitle {
                font-size: 14px;
                font-weight: 700;
                color: #818cf8;
            }
            QLabel#BubbleBody {
                font-size: 14px;
                line-height: 1.6;
                color: #f1f5f9;
            }
            QLabel#FeedbackState {
                color: #34d399;
                font-size: 12px;
                font-weight: 600;
            }
            QLabel#FeedbackPrompt {
                color: #94a3b8;
                font-size: 13px;
                font-weight: 600;
            }
            QFrame#PanelCard, QFrame#TopModelCard {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 18px;
            }
            QFrame#ChatBubble {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 18px;
            }
            QFrame#ChatBubble[role="user"] {
                background: rgba(99, 102, 241, 0.1);
                border: 1px solid rgba(99, 102, 241, 0.3);
            }
            QFrame#ChatBubble[role="assistant"] {
                background: rgba(16, 185, 129, 0.08);
                border: 1px solid rgba(16, 185, 129, 0.25);
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.04);
                color: #f1f5f9;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 12px;
                padding: 9px 16px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                border-color: rgba(99, 102, 241, 0.5);
                background: rgba(99, 102, 241, 0.15);
                color: #ffffff;
            }
            QPushButton:pressed {
                background: rgba(99, 102, 241, 0.25);
            }
            QPushButton:disabled {
                color: #475569;
                border-color: rgba(255, 255, 255, 0.04);
                background: rgba(255, 255, 255, 0.02);
            }
            QPushButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6366f1, stop:1 #8b5cf6);
                border-color: #818cf8;
                color: #ffffff;
            }
            QLineEdit, QPlainTextEdit, QTextBrowser, QListWidget, QTableWidget, QComboBox {
                background: #080d1a;
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 12px;
                padding: 10px 12px;
                selection-background-color: #6366f1;
            }
            QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
                border-color: #6366f1;
            }
            QTextBrowser {
                padding: 12px;
            }
            QListWidget::item, QTableWidget::item {
                padding: 10px;
                border-radius: 8px;
            }
            QListWidget::item:selected {
                background: rgba(99, 102, 241, 0.25);
                border: 1px solid rgba(99, 102, 241, 0.4);
                color: #ffffff;
            }
            QTabWidget::pane {
                border: 0;
                background: transparent;
            }
            QTabBar::tab {
                background: #0f172a;
                color: #94a3b8;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-bottom: 0;
                padding: 9px 16px;
                min-width: 100px;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                margin-right: 4px;
            }
            QTabBar::tab:selected {
                background: #1e293b;
                color: #ffffff;
                border-color: rgba(99, 102, 241, 0.4);
            }
            QTabBar::tab:hover:!selected {
                background: #152033;
                color: #e2e8f0;
            }
            QHeaderView::section {
                background: #0f172a;
                color: #94a3b8;
                border: 0;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                padding: 10px;
                font-weight: 600;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 8px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                border-radius: 4px;
                min-height: 28px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(99, 102, 241, 0.5);
            }
            QStatusBar {
                background: #0a0e1a;
                color: #94a3b8;
                border-top: 1px solid rgba(255, 255, 255, 0.06);
            }
            """
        )

    def _sync_nav_state(self, index: int) -> None:
        for current_index, button in self.nav_buttons.items():
            button.setChecked(current_index == index)

    def _on_tab_changed(self, index: int) -> None:
        self._sync_nav_state(index)
        self._ensure_tab_loaded(index)

    def _ensure_tab_loaded(self, index: int, *, force: bool = False) -> None:
        if not force and index in self._loaded_tabs:
            return
        if index == self.tabs.indexOf(self.music_tab):
            self.refresh_music_status()
            self.refresh_music_library()
        elif index == self.tabs.indexOf(self.memory_tab):
            self.load_knowledge_entries(self.memory_search_input.text().strip() or None)
        elif index == self.tabs.indexOf(self.documents_tab):
            self.load_documents()
        elif index == self.tabs.indexOf(self.training_tab):
            self.refresh_training()
        elif index == self.tabs.indexOf(self.plugins_tab):
            self.load_plugins()
        elif index == self.tabs.indexOf(self.system_tab):
            self.refresh_personality()
            self.refresh_system_monitor()
            self.refresh_error_history()
        self._loaded_tabs.add(index)

    def _poll_status_tick(self) -> None:
        self.refresh_status()
        if self.tabs.currentWidget() is self.system_tab:
            self.refresh_system_monitor()

    def _poll_music_tick(self) -> None:
        if self.tabs.currentWidget() is self.music_tab:
            self.refresh_music_status()

    def _render_sessions_list(self) -> None:
        filter_text = self.session_search_input.text().strip().lower() if hasattr(self, "session_search_input") else ""
        current_id = self.current_session_id
        self.sessions_list.clear()
        for session in self._sessions_snapshot:
            title = str(session.get("title") or "Nova conversa")
            if filter_text and filter_text not in title.lower():
                continue
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, dict(session))
            self.sessions_list.addItem(item)
            if str(session.get("id") or "") == current_id:
                self.sessions_list.setCurrentItem(item)

    def _clear_chat_messages(self) -> None:
        self._chat_bubbles.clear()
        while self.chat_messages_layout.count() > 1:
            item = self.chat_messages_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _scroll_chat_to_end(self) -> None:
        QTimer.singleShot(0, lambda: self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum()))

    def _update_chat_title(self, title: str) -> None:
        cleaned = str(title or "").strip() or "Conversa"
        self.chat_title_label.setText(cleaned)

    def _ensure_api(self) -> None:
        try:
            self.api_client.health()
        except Exception:
            self._start_api_process()
        self.refresh_status()
        self.load_sessions()
        self._ensure_tab_loaded(self.tabs.currentIndex(), force=True)

    def _start_api_process(self) -> None:
        if self.api_process and self.api_process.poll() is None:
            return
        root = Path(__file__).resolve().parents[2]
        venv_python = root / ".venv" / "Scripts" / "python.exe"
        python_executable = str(venv_python if venv_python.exists() else Path(sys.executable))
        env = os.environ.copy()
        pythonpath = env.get("PYTHONPATH", "")
        required_paths = [str(root / "src"), str(root)]
        env["PYTHONPATH"] = os.pathsep.join(required_paths + ([pythonpath] if pythonpath else []))
        self.api_process = subprocess.Popen(
            [python_executable, "-m", "assistant_api.server"],
            cwd=str(root),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.status_bar.showMessage("Iniciando API local...", 3000)
        QTimer.singleShot(1800, self.refresh_all)

    def refresh_all(self) -> None:
        self.refresh_status()
        self.load_sessions()
        self._ensure_tab_loaded(self.tabs.currentIndex(), force=True)

    def refresh_status(self) -> None:
        self._run_api_call(self.api_client.status, self._on_status_loaded, request_key="status")

    def refresh_error_history(self) -> None:
        self._run_api_call(self.api_client.diagnostics_errors, self._on_error_history_loaded, request_key="diagnostics_errors")

    def refresh_personality(self) -> None:
        self._run_api_call(self.api_client.personality, self._on_personality_loaded, request_key="personality")

    def save_personality(self) -> None:
        style_id = str(self.personality_style_input.currentData() or self.personality_style_input.currentText()).strip()
        custom = self.personality_custom_input.toPlainText().strip()
        if not style_id:
            self.status_bar.showMessage("Selecione um estilo antes de salvar.", 4000)
            return
        self.btn_personality_save.setEnabled(False)
        self._run_api_call(
            lambda: self.api_client.set_personality(style_id, custom),
            self._on_personality_saved,
        )

    def clear_error_history(self, older_than_days: int | None) -> None:
        if older_than_days is None:
            confirm = QMessageBox.question(self, "Limpar erros", "Limpar todo o historico de erros?")
        else:
            confirm = QMessageBox.question(self, "Apagar erros antigos", f"Apagar erros com mais de {older_than_days} dia(s)?")
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self._run_api_call(
            lambda: self.api_client.diagnostics_clear_errors(older_than_days),
            lambda payload: (self.status_bar.showMessage(str(payload.get("message", "Historico atualizado.")), 4000), self.refresh_error_history()),
        )

    def refresh_system_monitor(self) -> None:
        self._run_api_call(self.api_client.diagnostics_system, self._on_system_monitor_loaded, request_key="diagnostics_system")

    def toggle_performance_mode(self) -> None:
        target = "normal" if self._active_performance_mode == "light" else "light"
        self.btn_toggle_light_mode.setEnabled(False)
        self.status_bar.showMessage("Atualizando modo de desempenho...", 3000)
        self._run_api_call(lambda: self.api_client.set_performance_mode(target), self._on_performance_mode_changed)

    def load_sessions(self) -> None:
        self._run_api_call(self.api_client.list_sessions, self._on_sessions_loaded, request_key="sessions")

    def load_plugins(self) -> None:
        self._run_api_call(self.api_client.list_plugins, self._on_plugins_loaded, request_key="plugins")

    def refresh_music_status(self) -> None:
        self._run_api_call(self.api_client.music_status, self._on_music_status_loaded, request_key="music_status")

    def refresh_music_library(self, path: str | None = None) -> None:
        self._run_api_call(
            lambda current_path=path: self.api_client.music_library(current_path),
            self._on_music_library_loaded,
            request_key="music_library",
        )

    def load_knowledge_entries(self, query: str | None = None) -> None:
        self._run_api_call(
            lambda current_query=query: self.api_client.knowledge_entries(current_query),
            self._on_knowledge_entries_loaded,
            request_key="knowledge_entries",
        )

    def load_documents(self) -> None:
        self._run_api_call(self.api_client.documents, self._on_documents_loaded, request_key="documents")

    def refresh_training(self) -> None:
        self._run_api_call(self.api_client.training_status, self._on_training_status_loaded, request_key="training_status")
        self.load_training_examples(self.training_search_input.text().strip() or None)

    def load_training_examples(self, query: str | None = None) -> None:
        self._run_api_call(
            lambda current_query=query: self.api_client.training_examples(current_query),
            self._on_training_examples_loaded,
            request_key="training_examples",
        )

    def create_session(self) -> None:
        self._run_api_call(self.api_client.start_session, self._on_session_created)

    def send_message(self) -> None:
        message = self.chat_input.toPlainText().strip()
        if not message:
            return
        session_id = self.current_session_id or None
        self.btn_send.setEnabled(False)
        self._append_chat_bubble("user", message)
        self.chat_input.clear()
        self.chat_status_label.setText("Processando pelo orquestrador...")
        self._run_api_call(lambda: self.api_client.send_message(session_id, message), self._on_message_sent, self._on_background_error)

    def explain_message(self) -> None:
        message = self.explain_input.text().strip()
        if not message:
            return
        self._run_api_call(lambda: self.api_client.explain(self.current_session_id or None, message), self._on_explain_loaded)

    def send_music_command(self, command: str | None = None) -> None:
        payload = (command or self.music_command_input.text()).strip()
        if not payload:
            return
        self._run_api_call(lambda: self.api_client.music_command(payload), self._on_music_command_sent)
        if command is None:
            self.music_command_input.clear()

    def remove_selected_music_queue_item(self) -> None:
        current_item = self.music_queue_list.currentItem()
        if current_item is None:
            return
        item_id = str(current_item.data(Qt.ItemDataRole.UserRole) or "")
        if not item_id:
            return
        self._run_api_call(lambda: self.api_client.music_queue_remove(item_id), self._on_music_command_sent)

    def move_music_queue_item(self, delta: int) -> None:
        current_item = self.music_queue_list.currentItem()
        if current_item is None or not self._music_queue_snapshot:
            return
        item_id = str(current_item.data(Qt.ItemDataRole.UserRole) or "")
        ordered_ids = [str(item.get("id", "")) for item in self._music_queue_snapshot if item.get("id")]
        if item_id not in ordered_ids:
            return
        index = ordered_ids.index(item_id)
        target_index = index + delta
        if target_index < 0 or target_index >= len(ordered_ids):
            return
        ordered_ids[index], ordered_ids[target_index] = ordered_ids[target_index], ordered_ids[index]
        self._run_api_call(lambda: self.api_client.music_queue_reorder(ordered_ids), self._on_music_command_sent)

    def remove_selected_music_download(self) -> None:
        current_item = self.music_downloads_list.currentItem()
        if current_item is None:
            return
        job_id = str(current_item.data(Qt.ItemDataRole.UserRole) or "")
        if not job_id:
            return
        self._run_api_call(lambda: self.api_client.music_download_remove(job_id), self._on_music_command_sent)

    def clear_music_downloads(self) -> None:
        self._run_api_call(self.api_client.music_download_clear, self._on_music_command_sent)

    def set_music_volume_from_slider(self) -> None:
        self._run_api_call(lambda: self.api_client.music_set_volume(self.music_volume_slider.value()), self._on_music_command_sent)

    def seek_music_position(self) -> None:
        if self._music_slider_sync:
            return
        snapshot = self._music_snapshot or {}
        if not snapshot.get("can_seek"):
            return
        self._run_api_call(lambda: self.api_client.music_seek(self.music_progress_slider.value()), self._on_music_command_sent)

    def open_music_library_path(self) -> None:
        path = self.music_library_path_input.text().strip()
        self.refresh_music_library(path or None)

    def open_music_library_parent(self) -> None:
        parent_path = str((self._music_library_snapshot or {}).get("parent_path") or "")
        if parent_path:
            self.refresh_music_library(parent_path)

    def open_selected_music_library_item(self) -> None:
        current_item = self.music_library_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        if not isinstance(entry, dict):
            return
        path = str(entry.get("path", "") or "")
        if not path:
            return
        if entry.get("kind") == "directory":
            self.refresh_music_library(path)
            return
        self.enqueue_selected_music_library_item(False)

    def enqueue_selected_music_library_item(self, play_now: bool) -> None:
        current_item = self.music_library_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        if not isinstance(entry, dict):
            return
        path = str(entry.get("path", "") or "")
        if not path:
            return
        kind = str(entry.get("kind", "") or "")
        effective_play_now = bool(play_now and kind != "playlist")
        self._run_api_call(
            lambda current_path=path, current_play_now=effective_play_now: self.api_client.music_library_enqueue(current_path, play_now=current_play_now),
            self._on_music_command_sent,
        )

    def search_knowledge_entries(self) -> None:
        self.load_knowledge_entries(self.memory_search_input.text().strip() or None)

    def search_training_examples(self) -> None:
        self.load_training_examples(self.training_search_input.text().strip() or None)

    def _csv_values(self, value: str) -> list[str]:
        return [item.strip() for item in str(value or "").split(",") if item.strip()]

    def save_training_example(self) -> None:
        query = self.training_query_input.toPlainText().strip()
        if not query:
            self.status_bar.showMessage("Escreva a pergunta do exemplo antes de salvar.", 4000)
            return
        payload = {
            "query": query,
            "ideal_answer": self.training_answer_input.toPlainText().strip(),
            "expected_action": self.training_action_input.currentText(),
            "expected_plugins": self._csv_values(self.training_plugins_input.text()),
            "expected_flags": self._csv_values(self.training_flags_input.text()),
            "style_tags": self._csv_values(self.training_style_tags_input.text()),
            "risk_tags": [],
            "quality_tags": self._csv_values(self.training_quality_tags_input.text()),
            "status": self.training_status_input.currentText(),
        }
        self._run_api_call(lambda: self.api_client.training_add_example(payload), self._on_training_example_saved)

    def train_auxiliary_router(self) -> None:
        self.btn_training_train.setEnabled(False)
        self.status_bar.showMessage("Treinando roteador auxiliar...", 4000)
        self._run_api_call(self.api_client.training_train_model, self._on_training_trained)

    def delete_selected_training_example(self) -> None:
        current_item = self.training_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        example_id = str(entry.get("id", "") or "") if isinstance(entry, dict) else ""
        if not example_id:
            return
        self._run_api_call(lambda: self.api_client.training_delete_example(example_id), self._on_training_example_deleted)

    def refresh_selected_knowledge_entry(self) -> None:
        current_item = self.memory_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        entry_id = str(entry.get("id", "") or "") if isinstance(entry, dict) else ""
        if not entry_id:
            return
        self._run_api_call(lambda: self.api_client.knowledge_refresh(entry_id), self._on_knowledge_refresh_finished)

    def delete_selected_knowledge_entry(self) -> None:
        current_item = self.memory_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        entry_id = str(entry.get("id", "") or "") if isinstance(entry, dict) else ""
        if not entry_id:
            return
        self._run_api_call(lambda: self.api_client.knowledge_delete(entry_id), self._on_knowledge_deleted)

    def upload_document(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(self, "Escolher PDF", str(Path.home()), "PDF (*.pdf)")
        if not path:
            return
        self._run_api_call(lambda current_path=path: self.api_client.upload_document(current_path), self._on_document_upload_finished)

    def reindex_selected_document(self) -> None:
        current_item = self.documents_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        document_id = str(entry.get("id", "") or "") if isinstance(entry, dict) else ""
        if not document_id:
            return
        self._run_api_call(lambda: self.api_client.reindex_document(document_id), self._on_document_action_finished)

    def delete_selected_document(self) -> None:
        current_item = self.documents_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        document_id = str(entry.get("id", "") or "") if isinstance(entry, dict) else ""
        if not document_id:
            return
        self._run_api_call(lambda: self.api_client.delete_document(document_id), self._on_document_deleted)

    def ask_about_selected_document(self) -> None:
        current_item = self.documents_list.currentItem()
        if current_item is None:
            return
        entry = current_item.data(Qt.ItemDataRole.UserRole) or {}
        if not isinstance(entry, dict):
            return
        title = str(entry.get("title") or entry.get("original_filename") or "documento")
        self.chat_input.setPlainText(f'No documento "{title}", ')
        self.tabs.setCurrentWidget(self.chat_tab)
        self.chat_input.setFocus()

    def _run_api_call(self, fn, on_success, on_error=None, *, request_key: str | None = None) -> None:
        if request_key and request_key in self._inflight_requests:
            return
        if request_key:
            self._inflight_requests.add(request_key)
        worker = ApiWorker(fn)
        worker_id = id(worker)
        self._active_workers[worker_id] = worker

        def _cleanup_worker() -> None:
            self._active_workers.pop(worker_id, None)

        def _handle_finished(result) -> None:
            _cleanup_worker()
            if request_key:
                self._inflight_requests.discard(request_key)
            on_success(result)

        def _handle_failed(message: str) -> None:
            _cleanup_worker()
            if request_key:
                self._inflight_requests.discard(request_key)
            (on_error or self._on_background_error)(message)

        worker.signals.finished.connect(_handle_finished)
        worker.signals.failed.connect(_handle_failed)
        self.thread_pool.start(worker)

    def _on_status_loaded(self, payload: dict) -> None:
        provider = payload.get("provider", {})
        sessions = payload.get("sessions", {})
        loaded = bool(provider.get("loaded"))
        performance = payload.get("performance", {}) if isinstance(payload.get("performance"), dict) else {}
        feedback = payload.get("feedback", {}) if isinstance(payload.get("feedback"), dict) else {}
        feedback_counts = feedback.get("counts", {}) if isinstance(feedback.get("counts"), dict) else {}
        self.api_status_label.setText("Online")
        self.model_status_label.setText(f"{provider.get('model_name', 'modelo')} | {'carregado' if loaded else 'desligado'}")
        self._apply_performance_status(performance)
        self.session_status_label.setText(sessions.get("last_session_id", "Sem sessao"))
        self.chat_status_label.setText("Pronto" if loaded else "IA desligada. Voce pode ligar quando quiser.")
        self.top_model_label.setText(str(provider.get("model_name", "modelo")))
        self.top_model_state_label.setText("Online" if loaded else "Desligado")
        self.home_feedback_label.setText(f"{feedback_counts.get('like', 0)} likes • {feedback_counts.get('dislike', 0)} dislikes")
        self.sidebar_feedback_label.setText(f"Feedback ativo: {feedback_counts.get('total', 0)} referências")
        if self.tabs.currentWidget() is self.system_tab:
            self.system_status.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))
        music = payload.get("music")
        if isinstance(music, dict) and self.tabs.currentWidget() is self.music_tab:
            self._on_music_status_loaded(music)

    def _on_personality_loaded(self, payload: dict) -> None:
        active_style = str(payload.get("active_style") or "")
        styles = list(payload.get("available_styles", []) or [])
        self.personality_style_input.blockSignals(True)
        self.personality_style_input.clear()
        active_index = 0
        lines = [f"Ativo: {payload.get('active_label', active_style or '-')}", ""]
        for index, style in enumerate(styles):
            style_id = str(style.get("id") or "")
            label = str(style.get("label") or style_id)
            description = str(style.get("description") or "")
            self.personality_style_input.addItem(label, style_id)
            if style_id == active_style:
                active_index = index
            lines.append(f"- {label}: {description}")
        if styles:
            self.personality_style_input.setCurrentIndex(active_index)
        self.personality_style_input.blockSignals(False)
        if not self.personality_custom_input.hasFocus():
            self.personality_custom_input.setPlainText(str(payload.get("custom_instructions") or ""))
        self.personality_detail.setPlainText("\n".join(lines).strip())
        self.btn_personality_save.setEnabled(True)

    def _on_personality_saved(self, payload: dict) -> None:
        self.btn_personality_save.setEnabled(True)
        personality = payload.get("personality")
        if isinstance(personality, dict):
            self._on_personality_loaded(personality)
        self.status_bar.showMessage(str(payload.get("message", "Estilo atualizado.")), 4000)

    def _on_error_history_loaded(self, payload: dict) -> None:
        items = list(payload.get("items", []) or [])
        lines = [f"Total registrado: {payload.get('total', len(items))}", ""]
        if not items:
            lines.append("Nenhum erro registrado ainda.")
        for item in items:
            context = item.get("context", {}) if isinstance(item.get("context"), dict) else {}
            lines.extend(
                [
                    f"[{item.get('timestamp', '-')}] {item.get('source', 'erro')}",
                    str(item.get("message", "")),
                    json.dumps(context, ensure_ascii=False, indent=2),
                    "-" * 48,
                ]
            )
        self.system_errors_output.setPlainText("\n".join(lines))

    def _on_system_monitor_loaded(self, payload: dict) -> None:
        cpu = payload.get("cpu", {}) if isinstance(payload.get("cpu"), dict) else {}
        memory = payload.get("memory", {}) if isinstance(payload.get("memory"), dict) else {}
        disk = payload.get("disk", {}) if isinstance(payload.get("disk"), dict) else {}
        gpu = payload.get("gpu", {}) if isinstance(payload.get("gpu"), dict) else {}
        temperature = payload.get("temperature", {}) if isinstance(payload.get("temperature"), dict) else {}
        network = payload.get("network", {}) if isinstance(payload.get("network"), dict) else {}
        notes = list(payload.get("notes", []) or [])
        lines = [
            f"CPU: {self._format_percent(cpu.get('percent'))}",
            f"GPU: {self._format_percent(gpu.get('percent')) if gpu.get('available') else 'indisponivel'} {gpu.get('name', '')}",
            f"RAM: {self._format_percent(memory.get('percent'))} | {self._format_bytes(memory.get('used_bytes'))} de {self._format_bytes(memory.get('total_bytes'))}",
            f"SSD: {self._format_percent(disk.get('percent'))} | leitura {self._format_rate(disk.get('read_bytes_per_sec'))} | escrita {self._format_rate(disk.get('write_bytes_per_sec'))}",
            f"Temperatura: {str(temperature.get('celsius')) + ' C' if temperature.get('available') else 'indisponivel'}",
            f"Internet: down {self._format_rate(network.get('received_bytes_per_sec'))} | up {self._format_rate(network.get('sent_bytes_per_sec'))}",
        ]
        if notes:
            lines.extend(["", "Observacoes:", *[f"- {note}" for note in notes]])
        self.system_monitor_output.setPlainText("\n".join(lines))

    def _format_percent(self, value: object) -> str:
        try:
            return f"{float(value):.1f}%"
        except (TypeError, ValueError):
            return "-"

    def _format_bytes(self, value: object) -> str:
        try:
            number = float(value or 0)
        except (TypeError, ValueError):
            number = 0
        units = ["B", "KB", "MB", "GB", "TB"]
        index = 0
        while number >= 1024 and index < len(units) - 1:
            number /= 1024
            index += 1
        return f"{number:.1f} {units[index]}" if index else f"{number:.0f} {units[index]}"

    def _format_rate(self, value: object) -> str:
        return f"{self._format_bytes(value)}/s"

    def _on_sessions_loaded(self, sessions: list[dict]) -> None:
        self._sessions_snapshot = [dict(session) for session in sessions if isinstance(session, dict)]
        self._render_sessions_list()
        if sessions and not self.current_session_id:
            self.current_session_id = sessions[0]["id"]
            self.session_status_label.setText(self.current_session_id)
            self._update_chat_title(str(sessions[0].get("title") or "Conversa"))
            self._load_session_transcript(self.current_session_id)
        elif not sessions:
            self.create_session()

    def _on_plugins_loaded(self, plugins: list[dict]) -> None:
        self._ignore_plugin_changes = True
        self.plugins_table.setRowCount(len(plugins))
        for row, plugin in enumerate(plugins):
            enabled_item = QTableWidgetItem()
            enabled_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable
            )
            enabled_item.setCheckState(Qt.CheckState.Checked if plugin.get("enabled") else Qt.CheckState.Unchecked)
            enabled_item.setData(Qt.ItemDataRole.UserRole, plugin.get("id"))
            self.plugins_table.setItem(row, 0, enabled_item)
            self.plugins_table.setItem(row, 1, QTableWidgetItem(plugin.get("display_name", plugin.get("id", ""))))
            self.plugins_table.setItem(row, 2, QTableWidgetItem(plugin.get("kind", "")))
            self.plugins_table.setItem(row, 3, QTableWidgetItem(plugin.get("safety_level", "")))
            self.plugins_table.setItem(row, 4, QTableWidgetItem(", ".join(plugin.get("capabilities", []))))
        self._ignore_plugin_changes = False
        self._on_music_plugin_state_changed(plugins)

    def _on_session_created(self, payload: dict) -> None:
        self.current_session_id = payload.get("session_id", "")
        self._clear_chat_messages()
        self.session_status_label.setText(self.current_session_id or "Sem sessao")
        self._update_chat_title(str(payload.get("title") or "Nova conversa"))
        self.tabs.setCurrentWidget(self.chat_tab)
        self.load_sessions()

    def _on_session_selected(self, item: QListWidgetItem) -> None:
        payload = item.data(Qt.ItemDataRole.UserRole) or {}
        session_id = str(payload.get("id", "") if isinstance(payload, dict) else payload)
        self.current_session_id = session_id
        self.session_status_label.setText(session_id)
        if isinstance(payload, dict):
            self._update_chat_title(str(payload.get("title") or "Conversa"))
        self.tabs.setCurrentWidget(self.chat_tab)
        self._load_session_transcript(session_id)

    def _load_session_transcript(self, session_id: str) -> None:
        self._run_api_call(
            lambda: self.api_client.get_session(session_id),
            self._on_session_loaded,
            request_key=f"session:{session_id}",
        )

    def _on_session_loaded(self, payload: dict) -> None:
        self._clear_chat_messages()
        self._update_chat_title(str(payload.get("title") or "Conversa"))
        for turn in payload.get("turns", []):
            self._append_chat_bubble(
                turn.get("role", "assistant"),
                turn.get("text", ""),
                turn.get("sources", []),
                turn_id=str(turn.get("id", "") or ""),
                feedback=turn.get("feedback", {}),
            )

    def _on_message_sent(self, payload: dict) -> None:
        self.btn_send.setEnabled(True)
        self.current_session_id = payload.get("session_id", self.current_session_id)
        self.session_status_label.setText(self.current_session_id or "Sem sessao")
        cache_origin = str(payload.get("cache_origin", "") or "")
        self._append_chat_bubble(
            "assistant",
            payload.get("answer", ""),
            payload.get("sources", []),
            turn_id=str(payload.get("assistant_turn_id", "") or ""),
            feedback={},
            cache_origin=cache_origin,
        )
        self.chat_status_label.setText(self._cache_origin_status_message(cache_origin))
        QTimer.singleShot(700, self.load_sessions)
        if self.tabs.currentWidget() is self.memory_tab:
            self.load_knowledge_entries(self.memory_search_input.text().strip() or None)

    def _on_model_toggled(self, payload: dict) -> None:
        self.status_bar.showMessage(payload.get("message", "Estado do modelo atualizado."), 4000)
        self.refresh_status()

    def _apply_performance_status(self, performance: dict) -> None:
        active_mode = str(performance.get("active_mode") or "normal")
        available = list(performance.get("available_modes", []) or [])
        label = "Leve" if active_mode == "light" else "Normal"
        for item in available:
            if item.get("id") == active_mode:
                label = str(item.get("label") or label)
                break
        limits = performance.get("limits", {}) if isinstance(performance.get("limits"), dict) else {}
        threads = limits.get("n_threads", "-")
        self._active_performance_mode = active_mode
        self.performance_mode_label.setText(f"{label} | {threads} threads")
        self.btn_toggle_light_mode.setText("Voltar ao normal" if active_mode == "light" else "Ativar modo leve")
        self.btn_toggle_light_mode.setEnabled(True)

    def _on_performance_mode_changed(self, payload: dict) -> None:
        self.btn_toggle_light_mode.setEnabled(True)
        if isinstance(payload.get("performance"), dict):
            self._apply_performance_status(payload["performance"])
        self.status_bar.showMessage(str(payload.get("message", "Modo de desempenho atualizado.")), 5000)
        self.refresh_status()

    def _on_explain_loaded(self, payload: dict) -> None:
        self.explain_output.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))

    def _on_music_status_loaded(self, payload: dict) -> None:
        self._music_snapshot = dict(payload)
        enabled = bool(payload.get("plugin_enabled"))
        bridge_available = bool(payload.get("bridge_available", True))
        self.music_plugin_status_label.setText("Ativo" if enabled else "Desativado")
        self.music_state_label.setText(str(payload.get("state", "-")))
        track = str(payload.get("current_track", "") or "-")
        artist = str(payload.get("artist", "") or "")
        self.music_track_label.setText(f"{track} | {artist}".strip(" |"))
        volume = int(payload.get("volume_percent", 0) or 0)
        self.music_volume_label.setText(f"{volume}%")
        self.music_backend_label.setText(str(payload.get("playback_backend", "-")))
        self.music_output_label.setText(str(payload.get("output_device_label", "Padrao do sistema")))
        self.music_volume_value_label.setText(f"{volume}%")
        if not self.music_volume_slider.isSliderDown():
            self.music_volume_slider.setValue(volume)

        duration_ms = max(0, int(payload.get("duration_ms", 0) or 0))
        position_ms = max(0, int(payload.get("position_ms", 0) or 0))
        can_seek = bool(payload.get("can_seek")) and duration_ms > 0
        self.music_elapsed_label.setText(self._format_ms(position_ms))
        self.music_total_label.setText(self._format_ms(duration_ms))
        self._music_slider_sync = True
        try:
            self.music_progress_slider.setEnabled(can_seek)
            self.btn_music_seek_apply.setEnabled(can_seek)
            self.music_progress_slider.setRange(0, max(duration_ms, 1))
            if not self.music_progress_slider.isSliderDown():
                self.music_progress_slider.setValue(min(position_ms, max(duration_ms, 1)))
        finally:
            self._music_slider_sync = False

        self._music_queue_snapshot = list(payload.get("queue", []) or [])
        self._music_history_snapshot = list(payload.get("history", []) or [])
        downloads = list(payload.get("pending_downloads", []) or [])
        download_in_progress = payload.get("download_in_progress") or {}
        if isinstance(download_in_progress, dict) and download_in_progress:
            downloads = [dict(download_in_progress, in_progress=True)] + downloads
        self._music_download_snapshot = downloads
        self._populate_music_list(
            self.music_queue_list,
            self._music_queue_snapshot,
            lambda item: f"{item.get('titulo_original') or item.get('titulo') or '-'} | {item.get('artista') or item.get('origem') or 'sem origem'}",
        )
        self._populate_music_list(
            self.music_history_list,
            self._music_history_snapshot,
            lambda item: f"{item.get('titulo_original') or item.get('titulo') or '-'} | {item.get('motivo') or 'evento'}",
            role_key="ts",
        )
        self._populate_music_list(
            self.music_downloads_list,
            self._music_download_snapshot,
            lambda item: f"{item.get('source') or '-'} | {item.get('kind') or 'download'}{' | baixando agora' if item.get('in_progress') else ''}",
            role_key="id",
        )

        auto_waiting = bool(payload.get("awaiting_auto_mode"))
        self.btn_music_auto_yes.setEnabled(enabled and bridge_available)
        self.btn_music_auto_no.setEnabled(enabled and bridge_available)
        if not bridge_available:
            self.music_message.setText("O motor legado de musica nao foi encontrado. Verifique a pasta legacy_snapshot.")
        elif auto_waiting:
            self.music_message.setText('A fila terminou. Use "sim" para ativar o modo automatico ou "nao" para recusar.')
        elif not self.music_message.text().strip() or self.music_message.text().startswith("Carregando"):
            self.music_message.setText("Plugin de musica pronto." if enabled else "Ative o plugin music_media na aba Plugins para usar musica.")

    def _on_music_command_sent(self, payload: dict) -> None:
        self.music_message.setText(str(payload.get("message", "")))
        snapshot = payload.get("snapshot")
        if isinstance(snapshot, dict):
            self._on_music_status_loaded(snapshot)
        if (self._music_library_snapshot or {}).get("current_path"):
            self.refresh_music_library(str(self._music_library_snapshot.get("current_path") or ""))
        self.status_bar.showMessage(str(payload.get("message", "Comando de musica executado.")), 5000)

    def _on_music_library_loaded(self, payload: dict) -> None:
        self._music_library_snapshot = dict(payload)
        current_path = str(payload.get("current_path", "") or "")
        if not self.music_library_path_input.hasFocus():
            self.music_library_path_input.setText(current_path)

        while self.music_library_roots_layout.count():
            item = self.music_library_roots_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        roots = list(payload.get("roots", []) or [])
        for root in roots:
            if not isinstance(root, dict):
                continue
            path = str(root.get("path", "") or "")
            button = QPushButton(str(root.get("label", root.get("id", "Pasta"))))
            button.setEnabled(path != current_path)
            button.clicked.connect(lambda _, current_root=path: self.refresh_music_library(current_root))
            self.music_library_roots_layout.addWidget(button)
        self.music_library_roots_layout.addStretch(1)

        self.music_library_list.clear()
        items = list(payload.get("items", []) or [])
        if not items:
            empty = QListWidgetItem(str(payload.get("message", "Nenhum arquivo de audio encontrado nesta pasta.")))
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.music_library_list.addItem(empty)
        else:
            for entry in items:
                if not isinstance(entry, dict):
                    continue
                kind = str(entry.get("kind", "") or "")
                kind_label = "Pasta" if kind == "directory" else "Playlist" if kind == "playlist" else "Audio"
                label = f"{entry.get('name') or '-'} | {kind_label}"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, dict(entry))
                self.music_library_list.addItem(item)

        self.btn_music_library_up.setEnabled(bool(payload.get("parent_path")))
        self._update_music_library_action_state()

    def _on_knowledge_entries_loaded(self, payload: dict) -> None:
        memory_enabled = bool(payload.get("enabled", True))
        items = list(payload.get("items", []) or [])
        self._knowledge_entries_snapshot = [item for item in items if isinstance(item, dict)]
        self.memory_list.clear()
        if not memory_enabled:
            self.memory_count_label.setText("desativada")
            empty = QListWidgetItem("Memoria compartilhada desativada.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.memory_list.addItem(empty)
            self.memory_detail.setPlainText(
                "A memoria compartilhada persistente foi desativada para evitar reciclar respostas ainda nao avaliadas."
            )
            self.btn_memory_refresh_entry.setEnabled(False)
            self.btn_memory_delete_entry.setEnabled(False)
            return

        self.memory_count_label.setText(f"{int(payload.get('total', len(self._knowledge_entries_snapshot)) or 0)} entradas")
        if not self._knowledge_entries_snapshot:
            empty = QListWidgetItem("Nenhuma resposta estavel salva.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.memory_list.addItem(empty)
            self.memory_detail.setPlainText("Nenhuma resposta estavel salva ainda.")
            self.btn_memory_refresh_entry.setEnabled(False)
            self.btn_memory_delete_entry.setEnabled(False)
            return

        for entry in self._knowledge_entries_snapshot:
            label = f"[{entry.get('status', 'salva')}] {entry.get('display_query', '-')}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, dict(entry))
            self.memory_list.addItem(item)

        if self.memory_list.count():
            self.memory_list.setCurrentRow(0)
        current_item = self.memory_list.currentItem()
        self._render_knowledge_detail(current_item.data(Qt.ItemDataRole.UserRole) if current_item is not None else {})
        self.btn_memory_refresh_entry.setEnabled(True)
        self.btn_memory_delete_entry.setEnabled(True)

    def _on_knowledge_refresh_finished(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "Entrada atualizada.")), 4000)
        self.load_knowledge_entries(self.memory_search_input.text().strip() or None)

    def _on_knowledge_deleted(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "Entrada removida.")), 4000)
        self.load_knowledge_entries(self.memory_search_input.text().strip() or None)

    def _on_documents_loaded(self, payload: dict) -> None:
        items = list(payload.get("items", []) or [])
        self._documents_snapshot = [item for item in items if isinstance(item, dict)]
        self.documents_list.clear()
        self.documents_count_label.setText(f"{int(payload.get('total', len(self._documents_snapshot)) or 0)} PDFs")
        if not self._documents_snapshot:
            empty = QListWidgetItem("Nenhum PDF importado.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.documents_list.addItem(empty)
            self.documents_detail.setPlainText("Nenhum PDF importado ainda.")
            self.btn_documents_reindex.setEnabled(False)
            self.btn_documents_delete.setEnabled(False)
            self.btn_documents_ask.setEnabled(False)
            return

        for entry in self._documents_snapshot:
            label = f"[{entry.get('status', 'pronto')}] {entry.get('title', entry.get('original_filename', '-'))}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, dict(entry))
            self.documents_list.addItem(item)

        if self.documents_list.count():
            self.documents_list.setCurrentRow(0)
        current_item = self.documents_list.currentItem()
        self._render_document_detail(current_item.data(Qt.ItemDataRole.UserRole) if current_item is not None else {})
        self.btn_documents_reindex.setEnabled(True)
        self.btn_documents_delete.setEnabled(True)
        self.btn_documents_ask.setEnabled(True)

    def _on_document_upload_finished(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "PDF importado.")), 5000)
        self.load_documents()

    def _on_document_action_finished(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "PDF atualizado.")), 5000)
        self.load_documents()

    def _on_document_deleted(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "PDF removido.")), 5000)
        self.load_documents()

    def _on_training_status_loaded(self, payload: dict) -> None:
        self._training_status_snapshot = dict(payload)
        counts = payload.get("counts", {}) if isinstance(payload.get("counts"), dict) else {}
        router = payload.get("router", {}) if isinstance(payload.get("router"), dict) else {}
        lines = [
            f"Treinamento: {'ativo' if payload.get('enabled') else 'desativado'}",
            f"Curados: {counts.get('curated', 0)} | Rascunhos: {counts.get('draft', 0)} | Rejeitados: {counts.get('rejected', 0)}",
            f"Uso automatico: {'sim' if payload.get('auto_use_trained_router') else 'nao'}",
            f"Modelo: {'existe' if router.get('model_exists') else 'ainda nao existe'}",
            f"Treinado em: {router.get('trained_at', '-') or '-'}",
            f"Confianca minima: {router.get('min_confidence', '-')}",
        ]
        self.training_status_detail.setPlainText("\n".join(lines))

    def _on_training_examples_loaded(self, payload: dict) -> None:
        items = list(payload.get("items", []) or [])
        self._training_examples_snapshot = [item for item in items if isinstance(item, dict)]
        self.training_list.clear()
        self.training_count_label.setText(f"{int(payload.get('total', len(self._training_examples_snapshot)) or 0)} exemplos")
        if not self._training_examples_snapshot:
            empty = QListWidgetItem("Nenhum exemplo de treino salvo.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.training_list.addItem(empty)
            self.training_detail.setPlainText("Nenhum exemplo curado ainda.")
            self.btn_training_delete.setEnabled(False)
            return

        for entry in self._training_examples_snapshot:
            plugins = ", ".join(str(item) for item in entry.get("expected_plugins", []) or []) or "sem plugin"
            label = f"[{entry.get('status', 'curated')}] {entry.get('expected_action', 'direct_answer')} | {plugins} | {entry.get('query', '-')}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, dict(entry))
            self.training_list.addItem(item)

        if self.training_list.count():
            self.training_list.setCurrentRow(0)
        current_item = self.training_list.currentItem()
        self._render_training_detail(current_item.data(Qt.ItemDataRole.UserRole) if current_item is not None else {})
        self.btn_training_delete.setEnabled(True)

    def _on_training_example_saved(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "Exemplo de treino salvo.")), 4000)
        self.training_query_input.clear()
        self.training_answer_input.clear()
        self.training_plugins_input.clear()
        self.training_flags_input.clear()
        self.training_style_tags_input.clear()
        self.training_quality_tags_input.clear()
        self.refresh_training()

    def _on_training_example_deleted(self, payload: dict) -> None:
        self.status_bar.showMessage(str(payload.get("message", "Exemplo removido.")), 4000)
        self.refresh_training()

    def _on_training_trained(self, payload: dict) -> None:
        self.btn_training_train.setEnabled(True)
        self.status_bar.showMessage(str(payload.get("message", "Roteador auxiliar treinado.")), 5000)
        status = payload.get("status")
        if isinstance(status, dict):
            self._on_training_status_loaded(status)
        self.load_training_examples(self.training_search_input.text().strip() or None)

    def _on_music_plugin_state_changed(self, plugins: list[dict]) -> None:
        for plugin in plugins:
            if plugin.get("id") == "music_media":
                self.music_plugin_status_label.setText("Ativo" if plugin.get("enabled") else "Desativado")
                if not plugin.get("enabled"):
                    self.music_message.setText("Ative o plugin music_media para tocar musica, usar fila e historico.")
                break

    def _on_plugin_item_changed(self, item: QTableWidgetItem) -> None:
        if self._ignore_plugin_changes or item.column() != 0:
            return
        plugin_id = str(item.data(Qt.ItemDataRole.UserRole))
        enabled = item.checkState() == Qt.CheckState.Checked
        self._run_api_call(
            lambda: self.api_client.set_plugin_enabled(plugin_id, enabled),
            lambda _: (self.status_bar.showMessage(f"Plugin {plugin_id} atualizado.", 2500), self.refresh_all()),
        )

    def _on_music_volume_preview_changed(self, value: int) -> None:
        self.music_volume_value_label.setText(f"{value}%")

    def _update_music_library_action_state(self, *_args) -> None:
        current_item = self.music_library_list.currentItem()
        entry = current_item.data(Qt.ItemDataRole.UserRole) if current_item is not None else {}
        is_entry = isinstance(entry, dict) and bool(entry.get("path"))
        kind = str(entry.get("kind", "") or "") if is_entry else ""
        self.btn_music_library_open_selected.setEnabled(is_entry)
        self.btn_music_library_queue_selected.setEnabled(is_entry)
        self.btn_music_library_play_selected.setEnabled(is_entry and kind != "playlist")

    def _on_knowledge_entry_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None) -> None:
        entry = current.data(Qt.ItemDataRole.UserRole) if current is not None else {}
        is_entry = isinstance(entry, dict) and bool(entry.get("id"))
        self.btn_memory_refresh_entry.setEnabled(is_entry)
        self.btn_memory_delete_entry.setEnabled(is_entry)
        self._render_knowledge_detail(entry if isinstance(entry, dict) else {})

    def _on_document_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None) -> None:
        entry = current.data(Qt.ItemDataRole.UserRole) if current is not None else {}
        is_entry = isinstance(entry, dict) and bool(entry.get("id"))
        self.btn_documents_reindex.setEnabled(is_entry)
        self.btn_documents_delete.setEnabled(is_entry)
        self.btn_documents_ask.setEnabled(is_entry)
        self._render_document_detail(entry if isinstance(entry, dict) else {})

    def _on_training_example_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None) -> None:
        entry = current.data(Qt.ItemDataRole.UserRole) if current is not None else {}
        is_entry = isinstance(entry, dict) and bool(entry.get("id"))
        self.btn_training_delete.setEnabled(is_entry)
        self._render_training_detail(entry if isinstance(entry, dict) else {})

    def _render_knowledge_detail(self, entry: dict) -> None:
        if not entry:
            self.memory_detail.setPlainText("Selecione uma entrada para ver detalhes.")
            return
        lines = [
            f"Pergunta: {entry.get('display_query', '-')}",
            f"Status: {entry.get('status', 'salva')}",
            f"Origem: {entry.get('cache_origin', 'stable_store')}",
            f"Atualizada em: {entry.get('updated_at', '-')}",
            f"Ultimo uso: {entry.get('last_used_at', '-')}",
            f"Usos: {entry.get('use_count', 0)}",
            f"Fontes: {entry.get('source_count', 0)}",
            "",
            "Resposta:",
            str(entry.get("answer_preview", "Sem resumo disponivel.")),
        ]
        if entry.get("last_refresh_error"):
            lines.extend(["", f"Ultima falha: {entry.get('last_refresh_error', '')}"])
        self.memory_detail.setPlainText("\n".join(lines))

    def _render_document_detail(self, entry: dict) -> None:
        if not entry:
            self.documents_detail.setPlainText("Selecione um PDF para ver detalhes.")
            return
        lines = [
            f"Titulo: {entry.get('title', '-')}",
            f"Arquivo original: {entry.get('original_filename', '-')}",
            f"Status: {entry.get('status', 'pronto')}",
            f"Paginas: {entry.get('page_count', 0)}",
            f"Atualizado em: {entry.get('updated_at', '-')}",
        ]
        if entry.get("last_error"):
            lines.extend(["", f"Ultimo erro: {entry.get('last_error', '')}"])
        self.documents_detail.setPlainText("\n".join(lines))

    def _render_training_detail(self, entry: dict) -> None:
        if not entry:
            self.training_detail.setPlainText("Selecione um exemplo para ver detalhes.")
            return
        lines = [
            f"Pergunta: {entry.get('query', '-')}",
            f"Status: {entry.get('status', 'curated')}",
            f"Acao esperada: {entry.get('expected_action', 'direct_answer')}",
            f"Plugins: {', '.join(str(item) for item in entry.get('expected_plugins', []) or []) or '-'}",
            f"Flags: {', '.join(str(item) for item in entry.get('expected_flags', []) or []) or '-'}",
            f"Estilo: {', '.join(str(item) for item in entry.get('style_tags', []) or []) or '-'}",
            f"Risco: {', '.join(str(item) for item in entry.get('risk_tags', []) or []) or '-'}",
            f"Qualidade: {', '.join(str(item) for item in entry.get('quality_tags', []) or []) or '-'}",
            f"Criado em: {entry.get('created_at', '-')}",
            f"Atualizado em: {entry.get('updated_at', '-')}",
            "",
            "Resposta ideal:",
            str(entry.get("answer_preview", "") or "Nao cadastrada."),
        ]
        self.training_detail.setPlainText("\n".join(lines))

    def _cache_origin_status_message(self, cache_origin: str) -> str:
        if cache_origin == "feedback_store":
            return "Resposta reaproveitada do feedback validado."
        if cache_origin == "stable_store":
            return "Resposta servida da memoria compartilhada."
        if cache_origin == "memory_cache":
            return "Resposta servida do cache em memoria."
        return "Resposta concluida."

    def _submit_turn_feedback(self, turn_id: str, reaction: str, note_text: str, improved_answer_text: str) -> None:
        if not self.current_session_id or not turn_id:
            return
        self.chat_status_label.setText("Salvando feedback da resposta...")
        self._run_api_call(
            lambda current_session_id=self.current_session_id, current_turn_id=turn_id, current_reaction=reaction, current_note=note_text, current_improved=improved_answer_text: self.api_client.submit_turn_feedback(
                current_session_id,
                current_turn_id,
                reaction=current_reaction,
                note_text=current_note,
                improved_answer_text=current_improved,
            ),
            lambda payload, current_turn_id=turn_id: self._on_turn_feedback_saved(current_turn_id, payload),
            request_key=f"feedback:{turn_id}",
        )

    def _on_turn_feedback_saved(self, turn_id: str, payload: dict) -> None:
        item = payload.get("item", {}) if isinstance(payload.get("item"), dict) else {}
        bubble = self._chat_bubbles.get(turn_id)
        if bubble is not None:
            bubble.apply_feedback(
                {
                    "reaction": item.get("reaction", ""),
                    "note_text": item.get("note_text", ""),
                    "improved_answer_text": item.get("improved_answer_text", ""),
                    "updated_at": item.get("updated_at", ""),
                }
            )
        self.chat_status_label.setText("Feedback salvo e pronto para ajudar em respostas futuras.")
        self.status_bar.showMessage(str(payload.get("message", "Feedback salvo.")), 4000)
        QTimer.singleShot(1000, self.refresh_status)

    def _populate_music_list(self, widget: QListWidget, items: list[dict], text_fn, *, role_key: str = "id") -> None:
        widget.clear()
        for item in items:
            label = text_fn(item)
            row = QListWidgetItem(label)
            row.setData(Qt.ItemDataRole.UserRole, item.get(role_key, item.get("id", "")))
            widget.addItem(row)

    def _format_ms(self, value_ms: int) -> str:
        total_seconds = max(0, int(value_ms // 1000))
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"

    def _on_background_error(self, message: str) -> None:
        self.btn_send.setEnabled(True)
        if hasattr(self, "btn_toggle_light_mode"):
            self.btn_toggle_light_mode.setEnabled(True)
        if hasattr(self, "btn_training_train"):
            self.btn_training_train.setEnabled(True)
        if hasattr(self, "btn_personality_save"):
            self.btn_personality_save.setEnabled(True)
        try:
            self.api_client.diagnostics_log_error(
                "hub_background",
                message,
                {"tab": self.tabs.tabText(self.tabs.currentIndex()) if hasattr(self, "tabs") else ""},
            )
        except Exception:
            pass
        self.api_status_label.setText("Offline")
        self.chat_status_label.setText("Falha na comunicacao com a API.")
        self.status_bar.showMessage(message, 5000)

    def _append_chat_bubble(
        self,
        role: str,
        text: str,
        sources: list[dict] | None = None,
        *,
        turn_id: str = "",
        feedback: dict | None = None,
        cache_origin: str = "",
    ) -> None:
        bubble = ChatBubble(
            role=role,
            text=str(text or ""),
            sources=sources or [],
            turn_id=turn_id,
            feedback=feedback or {},
            cache_origin=cache_origin,
            feedback_handler=self._submit_turn_feedback,
        )
        insert_index = max(0, self.chat_messages_layout.count() - 1)
        self.chat_messages_layout.insertWidget(insert_index, bubble)
        if turn_id:
            self._chat_bubbles[turn_id] = bubble
        self._scroll_chat_to_end()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.api_process and self.api_process.poll() is None:
            self.api_process.terminate()
        super().closeEvent(event)


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    window = HubWindow()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
