from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.providers.base import LLMProvider
from assistant_core.legacy_music import LegacyMusicBridge
from assistant_core.settings import AppSettings
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask, ProviderResult


def _escape_pdf_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_test_pdf(pages: list[str]) -> bytes:
    safe_pages = pages or [""]
    font_object_id = 3 + len(safe_pages) * 2
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
    }
    kids: list[str] = []
    for index, page_text in enumerate(safe_pages):
        page_object_id = 3 + index * 2
        content_object_id = page_object_id + 1
        kids.append(f"{page_object_id} 0 R")
        stream = f"BT /F1 12 Tf 72 720 Td ({_escape_pdf_text(page_text)}) Tj ET".encode("latin-1", errors="ignore")
        objects[page_object_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_object_id} 0 R >> >> /Contents {content_object_id} 0 R >>"
        ).encode("latin-1", errors="ignore")
        objects[content_object_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1", errors="ignore")
            + stream
            + b"\nendstream"
        )
    objects[2] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(safe_pages)} >>".encode("latin-1", errors="ignore")
    objects[font_object_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    parts = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets: dict[int, int] = {}
    for object_id in sorted(objects):
        offsets[object_id] = sum(len(part) for part in parts)
        parts.append(f"{object_id} 0 obj\n".encode("latin-1"))
        parts.append(objects[object_id])
        parts.append(b"\nendobj\n")

    xref_offset = sum(len(part) for part in parts)
    max_object_id = max(objects)
    xref = [f"xref\n0 {max_object_id + 1}\n".encode("latin-1"), b"0000000000 65535 f \n"]
    for object_id in range(1, max_object_id + 1):
        xref.append(f"{offsets[object_id]:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {max_object_id + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("latin-1")
    )
    return b"".join(parts + xref + [trailer])


class FakeProvider(LLMProvider):
    def __init__(self) -> None:
        self.generate_calls = 0
        self.classify_calls = 0
        self.ensure_calls = 0
        self.unload_calls = 0
        self.loaded = False

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        self.generate_calls += 1
        prompt = messages[-1]["content"]
        return ProviderResult(text=f"fake-response::{prompt[:80]}", model_name="fake-provider")

    async def classify(self, text: str) -> str:
        self.classify_calls += 1
        return "direct_answer"

    async def ensure_loaded(self) -> tuple[bool, str]:
        self.ensure_calls += 1
        self.loaded = True
        return True, "ok"

    async def unload(self) -> tuple[bool, str]:
        self.unload_calls += 1
        self.loaded = False
        return True, "ok"

    def status(self) -> dict[str, object]:
        return {"loaded": self.loaded, "model_name": "fake-provider", "error": ""}


class FakePlugin(AssistantPlugin):
    def __init__(
        self,
        plugin_id: str,
        *,
        enabled_by_default: bool = True,
        summary: str = "evidence ok",
        temporal: bool = False,
        direct_response: str = "",
        persistable: bool = True,
        can_handle_result: bool = True,
    ) -> None:
        self.calls = 0
        self.descriptor = PluginDescriptor(
            id=plugin_id,
            display_name=plugin_id,
            capabilities=[plugin_id],
            enabled_by_default=enabled_by_default,
            safety_level="medium",
            kind="retrieval",
        )
        self.summary = summary
        self.temporal = temporal
        self.direct_response = direct_response
        self.persistable = persistable
        self.can_handle_result = can_handle_result

    def can_handle(self, text: str) -> bool:
        return self.can_handle_result

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        return [PluginTask(id=f"{self.descriptor.id}-task", plugin_id=self.descriptor.id, query=text)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        self.calls += 1
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=self.summary,
            data={"query": task.query},
            sources=[{"label": self.descriptor.id, "url": f"https://example.com/{self.descriptor.id}", "snippet": self.summary}],
            temporal=self.temporal,
            direct_response=self.direct_response,
            persistable=self.persistable,
        )


class FailingPlugin(FakePlugin):
    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        self.calls += 1
        raise RuntimeError("plugin failure")


class FakeMusicBridge(LegacyMusicBridge):
    def __init__(self) -> None:
        self.commands: list[str] = []
        self.queue_ids: list[list[str]] = []
        self.download_ids: list[str] = []
        self.volume_values: list[int] = []
        self.seek_values: list[int] = []
        self.local_enqueue_calls: list[tuple[str, bool]] = []
        self.available = True
        self.current_audio_path: Path | None = None
        self.snapshot = {
            "bridge_available": True,
            "state": "parado",
            "current_track": "",
            "artist": "",
            "source_query": "",
            "queue": [
                {"id": "q1", "titulo": "Faixa 1", "titulo_original": "Faixa 1", "artista": "Artista A", "origem": "youtube"},
                {"id": "q2", "titulo": "Faixa 2", "titulo_original": "Faixa 2", "artista": "Artista B", "origem": "local"},
            ],
            "history": [
                {"id": "h1", "titulo": "Historico 1", "titulo_original": "Historico 1", "motivo": "track_finished", "origem": "youtube", "ts": 1},
            ],
            "pending_downloads": [
                {"id": "d2", "source": "download teste", "kind": "search", "tocar_agora": False},
            ],
            "download_in_progress": {},
            "automatic_mode": False,
            "shuffle_mode": False,
            "repeat_mode": False,
            "has_current": False,
            "awaiting_auto_mode": False,
            "can_request_similar": False,
            "last_track_event": "",
            "position_ms": 45000,
            "duration_ms": 180000,
            "progress_available": True,
            "can_seek": True,
            "volume_percent": 80,
            "output_device_label": "Padrao do sistema",
            "playback_backend": "pygame",
        }

    def is_available(self) -> bool:
        return self.available

    def is_music_command(self, text: str) -> bool:
        normalized = text.strip().lower()
        return normalized.startswith("tocar ") or normalized in {"pular", "pausar", "continuar", "parar", "fila"}

    def get_snapshot(self) -> dict:
        return dict(self.snapshot)

    def get_current_audio_path(self) -> Path | None:
        return self.current_audio_path

    def execute_command(self, command: str):
        self.commands.append(command)
        if command.startswith("tocar "):
            self.snapshot["state"] = "tocando"
            self.snapshot["current_track"] = command[6:]
            self.snapshot["has_current"] = True
        elif command == "sim":
            self.snapshot["automatic_mode"] = True
            self.snapshot["awaiting_auto_mode"] = False
        elif command == "nao":
            self.snapshot["automatic_mode"] = False
            self.snapshot["awaiting_auto_mode"] = False
        return type(
            "MusicResult",
            (),
            {"ok": True, "message": f"executado::{command}", "snapshot": dict(self.snapshot)},
        )()

    def remove_queue_item(self, item_id: str):
        self.snapshot["queue"] = [item for item in self.snapshot["queue"] if item.get("id") != item_id]
        return type("MusicResult", (), {"ok": True, "message": f"queue_removed::{item_id}", "snapshot": dict(self.snapshot)})()

    def reorder_queue(self, ordered_ids: list[str]):
        self.queue_ids.append(list(ordered_ids))
        current = {item["id"]: item for item in self.snapshot["queue"]}
        self.snapshot["queue"] = [current[item_id] for item_id in ordered_ids if item_id in current]
        return type("MusicResult", (), {"ok": True, "message": "queue_reordered", "snapshot": dict(self.snapshot)})()

    def remove_download_job(self, job_id: str):
        self.download_ids.append(job_id)
        self.snapshot["pending_downloads"] = [item for item in self.snapshot["pending_downloads"] if item.get("id") != job_id]
        return type("MusicResult", (), {"ok": True, "message": f"download_removed::{job_id}", "snapshot": dict(self.snapshot)})()

    def clear_pending_downloads(self):
        self.snapshot["pending_downloads"] = []
        return type("MusicResult", (), {"ok": True, "message": "downloads_cleared", "snapshot": dict(self.snapshot)})()

    def set_volume(self, percent: int):
        self.volume_values.append(percent)
        self.snapshot["volume_percent"] = percent
        return type("MusicResult", (), {"ok": True, "message": f"volume::{percent}", "snapshot": dict(self.snapshot)})()

    def seek_to_ms(self, position_ms: int):
        self.seek_values.append(position_ms)
        self.snapshot["position_ms"] = position_ms
        return type("MusicResult", (), {"ok": True, "message": f"seek::{position_ms}", "snapshot": dict(self.snapshot)})()

    def enqueue_local_path(self, path: str, *, play_now: bool = False):
        self.local_enqueue_calls.append((path, play_now))
        queue = list(self.snapshot["queue"])
        queue.append(
            {
                "id": f"local-{len(queue) + 1}",
                "titulo": Path(path).stem or path,
                "titulo_original": Path(path).name or path,
                "artista": "Local",
                "origem": "local",
            }
        )
        self.snapshot["queue"] = queue
        return type("MusicResult", (), {"ok": True, "message": f"local::{path}::{play_now}", "snapshot": dict(self.snapshot)})()


def make_settings(base_dir: Path | None = None) -> AppSettings:
    root = base_dir or Path(tempfile.mkdtemp(prefix="assistant-orch-"))
    data_dir = root / "data"
    cache_dir = data_dir / "cache"
    sessions_dir = data_dir / "sessions"
    notes_dir = data_dir / "notes"
    runtime_state_dir = root / "runtime" / "state"
    for path in (data_dir, cache_dir, sessions_dir, notes_dir, runtime_state_dir, root / "models"):
        path.mkdir(parents=True, exist_ok=True)
    model_path = root / "models" / "fake.gguf"
    model_path.write_text("fake", encoding="utf-8")
    return AppSettings(
        project_root=root,
        config_path=root / "config" / "app.json",
        data_dir=data_dir,
        cache_dir=cache_dir,
        sessions_dir=sessions_dir,
        notes_dir=notes_dir,
        runtime_state_dir=runtime_state_dir,
        plugin_state_path=runtime_state_dir / "plugins.json",
        error_log_path=runtime_state_dir / "error_history.jsonl",
        model_path=model_path,
        api_host="0.0.0.0",
        api_port=8765,
        n_ctx=2048,
        max_tokens=256,
        temperature=0.2,
        n_threads=4,
        n_gpu_layers=0,
        max_parallel_plugin_tasks=3,
        plugin_timeout_s=2,
        global_evidence_timeout_s=4,
        session_context_turns=6,
        workspace_root=root,
        plugin_defaults={},
        knowledge_cache_enabled=True,
        knowledge_cache_db_path=data_dir / "stable_answers.sqlite3",
        knowledge_cache_stale_after_days=30,
        knowledge_cache_always_save_patterns=[],
        knowledge_cache_never_save_patterns=[],
        knowledge_cache_eligible_plugins=["web_search"],
        document_library_enabled=True,
        document_library_db_path=data_dir / "document_library.sqlite3",
        document_library_files_dir=data_dir / "documents" / "files",
        document_library_max_file_size_mb=20,
        document_library_chunk_size_chars=900,
        document_library_chunk_overlap_chars=160,
        document_library_embedding_model_path=root / "models" / "fake_emb.gguf",
        document_library_embedding_enabled=True,
        document_library_hybrid_enabled=True,
        document_library_semantic_threshold=0.30,
        document_library_rrf_k=60,
        document_library_bm25_weight=0.5,
        document_library_dense_weight=0.5,
        training_enabled=True,
        training_db_path=data_dir / "training_examples.sqlite3",
        training_model_path=data_dir / "training" / "auxiliary_router.json",
        training_min_confidence=0.42,
        training_auto_use_trained_router=True,
        training_curated_only=True,
        feedback_enabled=True,
        feedback_db_path=data_dir / "response_feedback.sqlite3",
        feedback_max_prompt_examples=3,
        performance_state_path=runtime_state_dir / "performance_mode.json",
        performance_active_mode="normal",
        performance_default_mode="normal",
        performance_modes={
            "normal": {
                "label": "Normal",
                "n_ctx": 2048,
                "max_tokens": 256,
                "n_threads": 4,
                "max_parallel_plugin_tasks": 3,
                "session_context_turns": 6,
            },
            "light": {
                "label": "Leve",
                "n_ctx": 3072,
                "max_tokens": 320,
                "n_threads": 4,
                "max_parallel_plugin_tasks": 2,
                "session_context_turns": 6,
            },
        },
        personality_state_path=runtime_state_dir / "personality.json",
        personality_active_style="companheiro",
        personality_custom_instructions="",
        personality_styles={
            "companheiro": {
                "label": "Companheiro",
                "description": "Natural e prestativo.",
                "prompt": "Fale de forma natural, clara e prestativa.",
            },
            "jarvis": {
                "label": "Jarvis",
                "description": "Assistente pessoal elegante.",
                "prompt": "Fale como um assistente pessoal elegante, proativo e calmo.",
            },
            "sarcastico": {
                "label": "Sarcastico",
                "description": "Humor seco e ironia leve.",
                "prompt": "Use humor seco e sarcasmo leve sem ser ofensivo.",
            },
            "zoeiro": {
                "label": "Zoeiro leve",
                "description": "Bate-papo informal e provocacao amistosa.",
                "prompt": "Tire onda de leve e mantenha a ajuda pratica.",
            },
        },
    )
