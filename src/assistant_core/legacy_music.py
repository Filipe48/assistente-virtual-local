from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from assistant_core.error_log import ErrorLogStore
from assistant_core.settings import AppSettings

STREAMABLE_AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".opus", ".flac", ".aac", ".wma", ".webm"}


def _normalize_music_command(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


@dataclass(slots=True)
class MusicCommandResult:
    ok: bool
    message: str
    snapshot: dict[str, Any]


class LegacyMusicBridge:
    def __init__(self, settings: AppSettings, error_log: ErrorLogStore | None = None) -> None:
        self.settings = settings
        self.error_log = error_log
        self._engine = None
        self._listener_registered = False
        self._last_event_payload: dict[str, Any] = {}
        self._legacy_root: Path | None = None
        self._availability_checked = False

    def _resolve_legacy_root(self, project_root: Path) -> Path | None:
        legacy_base = project_root / "legacy_snapshot"
        if not legacy_base.exists():
            return None
        candidates = sorted((path for path in legacy_base.iterdir() if path.is_dir()), reverse=True)
        for path in candidates:
            if (path / "sistema_musica.py").exists():
                return path
        return None

    def _get_legacy_root(self) -> Path | None:
        if not self._availability_checked:
            self._legacy_root = self._resolve_legacy_root(self.settings.project_root)
            self._availability_checked = True
        return self._legacy_root

    def is_available(self) -> bool:
        return self._get_legacy_root() is not None

    def _ensure_loaded(self):
        if self._engine is not None:
            return self._engine
        legacy_root = self._get_legacy_root()
        if legacy_root is None:
            raise FileNotFoundError("Nao encontrei um snapshot legado com sistema_musica.py")
        legacy_root_str = str(legacy_root)
        if legacy_root_str not in sys.path:
            sys.path.insert(0, legacy_root_str)
        module = importlib.import_module("sistema_musica")
        self._engine = getattr(module, "sistema_musica_global")
        if not self._listener_registered:
            try:
                self._engine.register_event_listener(self._on_legacy_event)
                self._listener_registered = True
            except Exception:
                self._listener_registered = False
        return self._engine

    def _on_legacy_event(self, event_name: str, payload: dict[str, Any]) -> None:
        self._last_event_payload = dict(payload or {})

    def is_music_command(self, text: str) -> bool:
        normalized = _normalize_music_command(text)
        if not normalized:
            return False
        return (
            normalized.startswith("tocar ")
            or normalized.startswith("adicionar ")
            or normalized.startswith("tocar playlist ")
            or normalized.startswith("adicionar essa musica a playlist ")
            or normalized.startswith("volume ")
            or normalized.startswith("buscar parecida")
            or normalized.startswith("procurar parecida")
            or normalized
            in {
                "pular",
                "proxima",
                "próxima",
                "proximo",
                "voltar",
                "anterior",
                "pausar",
                "pausa",
                "pause",
                "continuar",
                "retomar",
                "parar",
                "pare",
                "parar musica",
                "parar música",
                "salvar",
                "salvar musica",
                "salvar música",
                "salvar musica atual",
                "fila",
                "listar fila",
                "limpar fila",
                "sim",
                "nao",
                "não",
                "parar automatico",
                "parar automático",
                "modo aleatorio",
                "modo aleatório",
                "repetir",
                "repetir musica",
                "repetir música",
                "musica parecida",
                "música parecida",
            }
        )

    def get_snapshot(self) -> dict[str, Any]:
        try:
            engine = self._ensure_loaded()
            snapshot = dict(engine.get_snapshot())
            snapshot["bridge_available"] = True
            if self._last_event_payload:
                snapshot["last_event_payload"] = dict(self._last_event_payload)
            return snapshot
        except Exception as exc:
            self._log_error("Falha ao obter snapshot da musica.", {"erro": str(exc)})
            return {
                "bridge_available": False,
                "state": "indisponivel",
                "current_track": "",
                "artist": "",
                "source_query": "",
                "queue": [],
                "history": [],
                "pending_downloads": [],
                "download_in_progress": {},
                "automatic_mode": False,
                "shuffle_mode": False,
                "repeat_mode": False,
                "has_current": False,
                "awaiting_auto_mode": False,
                "can_request_similar": False,
                "last_track_event": "",
                "position_ms": 0,
                "duration_ms": 0,
                "progress_available": False,
                "can_seek": False,
                "volume_percent": 80,
                "output_device_label": "Padrao do sistema",
                "playback_backend": "pygame",
                "error": str(exc),
            }

    def get_current_audio_path(self) -> Path | None:
        try:
            engine = self._ensure_loaded()
            if hasattr(engine, "get_estado_contextual"):
                state = dict(engine.get_estado_contextual())
            else:
                state = dict(engine.get_snapshot())
            raw_path = str(state.get("file") or state.get("current_file") or "").strip()
            if not raw_path:
                return None
            path = Path(raw_path).expanduser()
            if not path.is_absolute():
                path = (self.settings.project_root / path).resolve()
            else:
                path = path.resolve()
            if not path.is_file() or path.suffix.lower() not in STREAMABLE_AUDIO_EXTENSIONS:
                return None
            return path
        except Exception as exc:
            self._log_error("Falha ao localizar audio atual para navegador.", {"erro": str(exc)})
            return None

    def _should_play_immediately(self, snapshot: dict[str, Any]) -> bool:
        if not isinstance(snapshot, dict):
            return True
        state = str(snapshot.get("state", "") or "").strip().lower()
        queue = snapshot.get("queue")
        pending_downloads = snapshot.get("pending_downloads")
        download_in_progress = snapshot.get("download_in_progress") or {}
        has_pending_work = any(
            (
                bool(snapshot.get("has_current")),
                isinstance(queue, list) and bool(queue),
                isinstance(pending_downloads, list) and bool(pending_downloads),
                isinstance(download_in_progress, dict) and bool(download_in_progress),
                state in {"tocando", "pausado", "carregando"},
            )
        )
        return not has_pending_work

    def execute_command(self, command: str) -> MusicCommandResult:
        raw = (command or "").strip()
        normalized = _normalize_music_command(raw)
        if not normalized:
            return MusicCommandResult(False, "Informe um comando de musica valido.", self.get_snapshot())

        try:
            engine = self._ensure_loaded()
            if normalized.startswith("tocar playlist "):
                playlist = raw[len("tocar playlist ") :].strip()
                playlist_path = self.settings.project_root / "playlists" / f"{playlist}.txt"
                message = engine.carregar_playlist(str(playlist_path))
                return MusicCommandResult(True, message, self.get_snapshot())
            if normalized.startswith("tocar "):
                query = raw[raw.lower().find("tocar ") + 6 :].strip()
                tocar_agora = self._should_play_immediately(dict(engine.get_snapshot()))
                message = engine.adicionar_musica(query, tocar_agora=tocar_agora)
                return MusicCommandResult(True, message, self.get_snapshot())
            if normalized.startswith("adicionar essa musica a playlist "):
                playlist = raw[raw.lower().find("adicionar essa musica a playlist ") + len("adicionar essa musica a playlist ") :].strip()
                message = engine.adicionar_musica_atual_na_playlist(playlist)
                return MusicCommandResult(True, message, self.get_snapshot())
            if normalized.startswith("adicionar "):
                query = raw[raw.lower().find("adicionar ") + 10 :].strip()
                message = engine.adicionar_musica(query, tocar_agora=False)
                return MusicCommandResult(True, message, self.get_snapshot())
            if normalized.startswith("volume "):
                digits = "".join(char for char in normalized if char.isdigit())
                if not digits:
                    return MusicCommandResult(False, "Informe um valor de volume entre 0 e 100.", self.get_snapshot())
                message = engine.set_volume(int(digits))
                return MusicCommandResult(True, message, self.get_snapshot())
            if normalized in {"musica parecida", "música parecida", "buscar parecida", "procurar parecida"}:
                message = engine.procurar_parecida_da_atual(tocar_agora=True)
                return MusicCommandResult(True, message, self.get_snapshot())

            resolved = self._resolve_exact_command(normalized)
            if resolved is None:
                return MusicCommandResult(False, "Nao reconheci esse comando de musica.", self.get_snapshot())
            message = self._dispatch_exact(engine, resolved)
            return MusicCommandResult(True, str(message), self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao executar comando de musica.", {"command": raw, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao executar o comando de musica: {exc}", self.get_snapshot())

    def remove_queue_item(self, item_id: str) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.remove_queue_item_by_id(item_id)
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao remover item da fila.", {"item_id": item_id, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao remover item da fila: {exc}", self.get_snapshot())

    def reorder_queue(self, ordered_ids: list[str]) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.reorder_queue(ordered_ids)
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao reordenar fila de musica.", {"ordered_ids": ordered_ids, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao reordenar fila: {exc}", self.get_snapshot())

    def remove_download_job(self, job_id: str) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.remove_download_job(job_id)
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao remover download pendente.", {"job_id": job_id, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao remover download pendente: {exc}", self.get_snapshot())

    def clear_pending_downloads(self) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.clear_pending_downloads()
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao limpar downloads pendentes.", {"erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao limpar downloads pendentes: {exc}", self.get_snapshot())

    def set_volume(self, percent: int) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.set_volume(percent)
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao ajustar volume.", {"percent": percent, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao ajustar volume: {exc}", self.get_snapshot())

    def seek_to_ms(self, position_ms: int) -> MusicCommandResult:
        try:
            engine = self._ensure_loaded()
            message = engine.seek_to_ms(position_ms)
            return MusicCommandResult(True, message, self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao buscar posicao da musica.", {"position_ms": position_ms, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao ajustar posicao: {exc}", self.get_snapshot())

    def _resolve_exact_command(self, normalized: str) -> str | None:
        aliases = {
            "proxima": "pular",
            "próxima": "pular",
            "proximo": "pular",
            "anterior": "voltar",
            "pausa": "pausar",
            "pause": "pausar",
            "retomar": "continuar",
            "pare": "parar",
            "parar musica": "parar",
            "parar música": "parar",
            "salvar musica": "salvar",
            "salvar música": "salvar",
            "salvar musica atual": "salvar",
            "listar fila": "fila",
            "nao": "nao",
            "não": "nao",
            "parar automático": "parar automatico",
            "modo aleatório": "modo aleatorio",
            "repetir música": "repetir musica",
        }
        if normalized in {
            "pular",
            "voltar",
            "pausar",
            "continuar",
            "parar",
            "salvar",
            "fila",
            "limpar fila",
            "sim",
            "nao",
            "parar automatico",
            "modo aleatorio",
            "repetir",
            "repetir musica",
        }:
            return normalized
        return aliases.get(normalized)

    def _dispatch_exact(self, engine, command: str) -> str:
        if command == "pular":
            return engine.pular()
        if command == "voltar":
            return engine.voltar()
        if command in {"pausar", "continuar"}:
            return engine.pausar_continuar()
        if command == "parar":
            return engine.parar_totalmente()
        if command == "salvar":
            return engine.salvar_musica_atual()
        if command == "fila":
            return engine.get_fila_formatada()
        if command == "limpar fila":
            with engine._lock:
                engine._fila.clear()
            engine._emit_event("queue_changed")
            return "Fila limpa."
        if command == "sim":
            return engine.ativar_modo_automatico()
        if command in {"nao", "parar automatico"}:
            return engine.desativar_modo_automatico()
        if command == "modo aleatorio":
            with engine._lock:
                engine.modo_aleatorio = not engine.modo_aleatorio
                enabled = bool(engine.modo_aleatorio)
            engine._emit_event("shuffle_mode_changed", {"shuffle_mode": enabled})
            return f"Modo aleatorio {'ativado' if enabled else 'desativado'}."
        if command in {"repetir", "repetir musica"}:
            with engine._lock:
                engine.modo_repetir_musica = not engine.modo_repetir_musica
                enabled = bool(engine.modo_repetir_musica)
            engine._emit_event("repeat_mode_changed", {"repeat_mode": enabled})
            return f"Repetir musica {'ativado' if enabled else 'desativado'}."
        return "Comando de musica nao suportado."

    def _log_error(self, message: str, context: dict[str, Any] | None = None) -> None:
        if self.error_log is not None:
            self.error_log.log("music_plugin", message, context=context or {})

    def enqueue_local_path(self, path: str, *, play_now: bool = False) -> MusicCommandResult:
        raw_path = (path or "").strip().strip('"')
        if not raw_path:
            return MusicCommandResult(False, "Informe um caminho valido.", self.get_snapshot())
        try:
            engine = self._ensure_loaded()
            target = Path(raw_path).expanduser()
            if not target.is_absolute():
                project_candidate = (self.settings.project_root / target).resolve()
                target = project_candidate if project_candidate.exists() else target.resolve()
            else:
                target = target.resolve()

            if not target.exists():
                return MusicCommandResult(False, "Nao encontrei esse caminho no notebook.", self.get_snapshot())

            if target.is_dir():
                message = engine.adicionar_pasta_local(str(target), tocar_agora=play_now)
                return MusicCommandResult(True, str(message), self.get_snapshot())

            if target.suffix.lower() == ".txt":
                message = engine.carregar_playlist(str(target))
                return MusicCommandResult(True, str(message), self.get_snapshot())

            message = engine.adicionar_arquivo_local(str(target), tocar_agora=play_now)
            ok = "nao consegui" not in str(message).lower()
            return MusicCommandResult(ok, str(message), self.get_snapshot())
        except Exception as exc:
            self._log_error("Falha ao enfileirar caminho local de musica.", {"path": raw_path, "erro": str(exc)})
            return MusicCommandResult(False, f"Falha ao adicionar caminho local: {exc}", self.get_snapshot())
