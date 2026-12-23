from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from pathlib import Path

from assistant_core.auxiliary_router import AuxiliaryTrainingRouter, train_auxiliary_router_model
from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.response_validator import ResponseValidator
from assistant_core.embeddings import LocalEmbeddingModel

from assistant_core.cache import TTLCache
from assistant_core.error_log import ErrorLogStore
from assistant_core.feedback_store import ResponseFeedbackRecord, ResponseFeedbackStore
from assistant_core.legacy_music import LegacyMusicBridge
from assistant_core.orchestrator import AssistantOrchestrator
from assistant_core.plugin_state import PluginStateStore
from assistant_core.plugins.contracts import PluginRegistry
from assistant_core.providers.base import LLMProvider
from assistant_core.providers.local_llama import LlamaCppProvider
from assistant_core.session_store import SessionStore
from assistant_core.settings import AppSettings, load_settings, save_performance_mode, save_personality_settings
from assistant_core.stable_answer_store import StableAnswerStore
from assistant_core.system_monitor import SystemMonitor
from assistant_core.training_store import TrainingExampleRecord, TrainingExampleStore
from assistant_core.types import ChatResult, SessionRecord
from assistant_core.utils import normalize_text, tokenize
from assistant_plugins.builtin import build_builtin_plugins

AUDIO_LIBRARY_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".ogg",
    ".m4a",
    ".opus",
    ".flac",
    ".aac",
    ".wma",
    ".webm",
}


def _discover_lan_ipv4_addresses() -> list[str]:
    addresses: set[str] = set()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            addresses.add(sock.getsockname()[0])
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        for item in socket.getaddrinfo(hostname, None, socket.AF_INET):
            addresses.add(str(item[4][0]))
    except OSError:
        pass

    filtered: list[str] = []
    for address in addresses:
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            continue
        if parsed.is_loopback or parsed.is_link_local or parsed.is_multicast or parsed.is_unspecified:
            continue
        filtered.append(address)
    return sorted(filtered)


class AssistantApplication:
    def __init__(
        self,
        settings: AppSettings | None = None,
        provider: LLMProvider | None = None,
        plugin_registry: PluginRegistry | None = None,
        session_store: SessionStore | None = None,
        error_log: ErrorLogStore | None = None,
        music_bridge: LegacyMusicBridge | None = None,
    ) -> None:
        self.settings = settings or load_settings()
        self.error_log = error_log or ErrorLogStore(self.settings.error_log_path)
        self.system_monitor = SystemMonitor(self.settings.project_root)
        self.session_store = session_store or SessionStore(self.settings.sessions_dir)
        self.plugin_state_store = PluginStateStore(self.settings.plugin_state_path, self.settings.plugin_defaults)
        self.music_bridge = music_bridge or LegacyMusicBridge(self.settings, self.error_log)
        embedding_model = (
            LocalEmbeddingModel(
                model_path=self.settings.document_library_embedding_model_path,
                n_threads=self.settings.n_threads,
            )
            if (self.settings.document_library_enabled and self.settings.document_library_embedding_enabled)
            else None
        )
        self.document_store = (
            DocumentLibraryStore(
                self.settings.document_library_db_path,
                files_dir=self.settings.document_library_files_dir,
                max_file_size_mb=self.settings.document_library_max_file_size_mb,
                chunk_size_chars=self.settings.document_library_chunk_size_chars,
                chunk_overlap_chars=self.settings.document_library_chunk_overlap_chars,
                embedding_model=embedding_model,
                hybrid_enabled=self.settings.document_library_hybrid_enabled,
                semantic_threshold=self.settings.document_library_semantic_threshold,
                rrf_k=self.settings.document_library_rrf_k,
                bm25_weight=self.settings.document_library_bm25_weight,
                dense_weight=self.settings.document_library_dense_weight,
            )
            if self.settings.document_library_enabled
            else None
        )
        self.stable_answer_store = (
            StableAnswerStore(
                self.settings.knowledge_cache_db_path,
                stale_after_days=self.settings.knowledge_cache_stale_after_days,
            )
            if self.settings.knowledge_cache_enabled
            else None
        )
        self.training_store = TrainingExampleStore(self.settings.training_db_path) if self.settings.training_enabled else None
        self.training_router = (
            AuxiliaryTrainingRouter(
                self.settings.training_model_path,
                min_confidence=self.settings.training_min_confidence,
                enabled=self.settings.training_auto_use_trained_router,
            )
            if self.settings.training_enabled
            else None
        )
        self.feedback_store = ResponseFeedbackStore(self.settings.feedback_db_path) if self.settings.feedback_enabled else None
        self.plugin_registry = plugin_registry or PluginRegistry(
            self.settings,
            self.plugin_state_store,
            build_builtin_plugins(self.settings, self.error_log, self.music_bridge, self.document_store),
        )
        self._owns_provider = provider is None
        self.provider = provider or LlamaCppProvider(self.settings)
        self._chat_lock = asyncio.Lock()
        self.orchestrator = self._build_orchestrator()

    def _build_orchestrator(self) -> AssistantOrchestrator:
        emb_model = getattr(self.document_store, "embedding_model", None) if self.document_store else None
        validator = ResponseValidator(embedding_model=emb_model)
        return AssistantOrchestrator(
            self.settings,
            self.provider,
            self.plugin_registry,
            query_cache=TTLCache(),
            evidence_cache=TTLCache(),
            answer_cache=TTLCache(),
            stable_answer_store=self.stable_answer_store,
            training_router=self.training_router,
            feedback_store=self.feedback_store,
            validator=validator,
        )

    def _apply_runtime_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.plugin_registry.settings = settings
        self.orchestrator.settings = settings
        if hasattr(self.orchestrator, "context_manager"):
            self.orchestrator.context_manager.settings = settings
        if hasattr(self.music_bridge, "settings"):
            self.music_bridge.settings = settings

    def _replace_provider_for_settings(self, settings: AppSettings) -> None:
        if self._owns_provider:
            self.provider = LlamaCppProvider(settings)
            self.orchestrator.provider = self.provider
            if hasattr(self.orchestrator, "context_manager"):
                self.orchestrator.context_manager.provider = self.provider
            return
        if hasattr(self.provider, "settings"):
            self.provider.settings = settings  # type: ignore[attr-defined]

    async def start_session(self, title: str = "Nova conversa") -> dict:
        record = self.session_store.create(title=title)
        return {"session_id": record.id, "title": record.title}

    async def list_sessions(self) -> list[dict]:
        return [record.to_dict() for record in self.session_store.list()]

    async def get_session(self, session_id: str) -> dict:
        record = self.session_store.get(session_id)
        if record is None:
            record = self.session_store.create()
        return record.to_dict()

    async def delete_session(self, session_id: str) -> dict:
        deleted = self.session_store.delete(session_id)
        if not deleted:
            raise KeyError(session_id)
        remaining = self.session_store.list()
        return {
            "ok": True,
            "message": "Conversa removida.",
            "deleted_session_id": session_id,
            "next_session_id": remaining[0].id if remaining else "",
        }

    async def chat(self, session_id: str | None, user_text: str) -> dict:
        async with self._chat_lock:
            try:
                record = self.session_store.ensure(session_id)
                recent_turns = [{"role": turn.role, "content": turn.text} for turn in record.turns]
                result = await self.orchestrator.answer(user_text, record.id, recent_turns)
                saved_record = self.session_store.append_turns(
                    record.id,
                    user_text=user_text,
                    assistant_text=result.answer,
                    sources=result.sources,
                )
                if saved_record.turns:
                    result.assistant_turn_id = saved_record.turns[-1].id
                return result.to_dict()
            except Exception as exc:
                self.error_log.log("chat", str(exc), context={"session_id": session_id or "", "user_text": user_text})
                raise

    async def chat_stream(self, session_id: str | None, user_text: str):
        queue: asyncio.Queue[dict] = asyncio.Queue()

        async def on_progress(event: dict) -> None:
            await queue.put({"type": "step", "data": event})

        async def on_token(token_text: str) -> None:
            await queue.put({"type": "token", "data": {"text": token_text}})

        async def worker():
            async with self._chat_lock:
                try:
                    record = self.session_store.ensure(session_id)
                    recent_turns = [{"role": turn.role, "content": turn.text} for turn in record.turns]
                    result = await self.orchestrator.answer(
                        user_text,
                        record.id,
                        recent_turns,
                        progress_callback=on_progress,
                        token_callback=on_token,
                    )
                    saved_record = self.session_store.append_turns(
                        record.id,
                        user_text=user_text,
                        assistant_text=result.answer,
                        sources=result.sources,
                    )
                    if saved_record.turns:
                        result.assistant_turn_id = saved_record.turns[-1].id
                    await queue.put({"type": "result", "data": result.to_dict()})
                except Exception as exc:
                    self.error_log.log("chat_stream", str(exc), context={"session_id": session_id or "", "user_text": user_text})
                    await queue.put({"type": "error", "data": {"message": str(exc)}})
                finally:
                    await queue.put({"type": "done"})

        task = asyncio.create_task(worker())
        try:
            while True:
                item = await queue.get()
                if item["type"] == "done":
                    break
                yield item
        finally:
            if not task.done():
                task.cancel()

    async def explain_orchestration(self, session_id: str | None, user_text: str) -> dict:
        record = self.session_store.ensure(session_id)
        recent_turns = [{"role": turn.role, "content": turn.text} for turn in record.turns]
        return await self.orchestrator.explain(user_text, record.id, recent_turns)

    async def list_knowledge_entries(self, query: str = "") -> dict:
        if self.stable_answer_store is None:
            return {"enabled": False, "items": [], "total": 0}
        items = [record.to_list_item() for record in self.stable_answer_store.list_entries(query)]
        return {"enabled": True, "items": items, "total": len(items)}

    async def refresh_knowledge_entry(self, entry_id: str) -> dict:
        if self.stable_answer_store is None:
            raise RuntimeError("Memoria compartilhada desativada.")
        record = self.stable_answer_store.get_by_id(entry_id)
        if record is None:
            raise KeyError(entry_id)

        previous_updated_at = record.updated_at
        try:
            result = await self.orchestrator.answer(
                record.display_query,
                f"knowledge-{entry_id}",
                [],
                force_refresh=True,
            )
        except Exception as exc:
            failed = self.stable_answer_store.record_refresh_failure(entry_id, str(exc))
            return {
                "ok": False,
                "message": f"Falha ao atualizar a entrada: {exc}",
                "item": failed.to_list_item() if failed else None,
            }

        if result.errors:
            error_message = "; ".join(result.errors)
            failed = self.stable_answer_store.record_refresh_failure(entry_id, error_message)
            return {
                "ok": False,
                "message": f"Falha ao atualizar a entrada: {error_message}",
                "item": failed.to_list_item() if failed else None,
            }

        updated = self.stable_answer_store.get_by_id(entry_id)
        if updated is None or updated.updated_at == previous_updated_at:
            updated = self.stable_answer_store.upsert_entry(
                normalized_query=record.normalized_query,
                display_query=record.display_query,
                answer_text=result.answer,
                sources=result.sources,
                plugin_ids=list(result.decision.needed_plugins),
                decision=result.decision.to_dict(),
                increment_use_count=1,
            )
        return {
            "ok": True,
            "message": "Entrada atualizada com sucesso.",
            "item": updated.to_list_item(),
        }

    async def delete_knowledge_entry(self, entry_id: str) -> dict:
        if self.stable_answer_store is None:
            raise RuntimeError("Memoria compartilhada desativada.")
        if not self.stable_answer_store.delete_entry(entry_id):
            raise KeyError(entry_id)
        return {"ok": True, "message": "Entrada removida com sucesso.", "id": entry_id}

    async def list_documents(self) -> dict:
        if self.document_store is None:
            return {"items": [], "total": 0}
        items = [record.to_list_item() for record in self.document_store.list_documents()]
        return {"items": items, "total": len(items)}

    async def list_training_examples(self, query: str = "", status: str = "") -> dict:
        if self.training_store is None:
            return {"items": [], "total": 0, "counts": {"total": 0}}
        records = self.training_store.list_examples(query=query, status=status)
        return {
            "items": [record.to_list_item() for record in records],
            "total": len(records),
            "counts": self.training_store.count_by_status(),
        }

    async def add_training_example(
        self,
        *,
        query: str,
        ideal_answer: str = "",
        expected_action: str = "direct_answer",
        expected_plugins: list[str] | None = None,
        expected_flags: list[str] | None = None,
        style_tags: list[str] | None = None,
        risk_tags: list[str] | None = None,
        quality_tags: list[str] | None = None,
        status: str = "curated",
    ) -> dict:
        if self.training_store is None:
            raise RuntimeError("Treinamento auxiliar desativado.")
        record = self.training_store.add_example(
            query=query,
            ideal_answer=ideal_answer,
            expected_action=expected_action,
            expected_plugins=expected_plugins or [],
            expected_flags=expected_flags or [],
            style_tags=style_tags or [],
            risk_tags=risk_tags or [],
            quality_tags=quality_tags or [],
            status=status,
        )
        return {"ok": True, "message": "Exemplo de treino salvo.", "item": record.to_list_item()}

    async def delete_training_example(self, example_id: str) -> dict:
        if self.training_store is None:
            raise RuntimeError("Treinamento auxiliar desativado.")
        if not self.training_store.delete_example(example_id):
            raise KeyError(example_id)
        return {"ok": True, "message": "Exemplo de treino removido.", "id": example_id}

    def get_feedback_status(self) -> dict:
        counts = self.feedback_store.count_by_reaction() if self.feedback_store is not None else {"like": 0, "dislike": 0, "total": 0}
        return {
            "enabled": self.settings.feedback_enabled,
            "db_path": str(self.settings.feedback_db_path),
            "max_prompt_examples": self.settings.feedback_max_prompt_examples,
            "counts": counts,
        }

    def _infer_feedback_training_route(self, query: str) -> tuple[str, list[str], list[str]]:
        normalized = normalize_text(query)
        tokens = set(tokenize(normalized))
        if not normalized:
            return "direct_answer", [], []

        expected_plugins: list[str] = []
        expected_flags: list[str] = []
        if self.orchestrator._is_music_command(normalized):
            expected_plugins.append("music_media")
            expected_flags.append("musica")
        elif self.orchestrator._wants_document_library(query):
            expected_plugins.append("document_library")
            expected_flags.append("documento")
        elif self.orchestrator._wants_web_lookup(normalized, tokens, []):
            expected_plugins.append("web_search")
            if self.orchestrator._is_temporal(normalized):
                expected_flags.append("temporal")
            if self.orchestrator._looks_like_product_lookup(normalized, tokens):
                expected_flags.append("produto_atual")

        if expected_plugins:
            return "gather_evidence", list(dict.fromkeys(expected_plugins)), list(dict.fromkeys(expected_flags))
        return "direct_answer", [], list(dict.fromkeys(expected_flags))

    def _feedback_record_to_training_example(self, record: ResponseFeedbackRecord) -> TrainingExampleRecord | None:
        if record.reaction == "dislike" and not record.has_corrective_guidance():
            return None

        ideal_answer = record.effective_reference_text()
        quality_tags = ["feedback_humano"]
        style_tags = ["aprendido_por_feedback"]
        risk_tags: list[str] = []
        if record.reaction == "like":
            quality_tags.append("resposta_boa")
        else:
            quality_tags.append("resposta_corrigida")
            risk_tags.append("resposta_rejeitada")
            if record.note_text and not record.improved_answer_text:
                ideal_answer = f"Correcao do usuario: {record.note_text}\n\nResposta anterior rejeitada: {record.answer_text}"

        expected_action, expected_plugins, expected_flags = self._infer_feedback_training_route(record.query_text)
        return TrainingExampleRecord(
            id=f"feedback_{record.id}",
            query=record.query_text,
            normalized_query=record.normalized_query,
            ideal_answer=ideal_answer,
            expected_action=expected_action,  # type: ignore[arg-type]
            expected_plugins=expected_plugins,
            expected_flags=expected_flags,
            style_tags=style_tags,
            risk_tags=risk_tags,
            quality_tags=quality_tags,
            status="curated",
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    def _feedback_training_examples(self) -> list[TrainingExampleRecord]:
        if self.feedback_store is None:
            return []
        records = self.feedback_store.list_entries()
        examples: list[TrainingExampleRecord] = []
        for record in records:
            example = self._feedback_record_to_training_example(record)
            if example is not None:
                examples.append(example)
        return examples

    def _router_training_records(self) -> tuple[list[TrainingExampleRecord], dict[str, int]]:
        manual_records = (
            self.training_store.get_training_examples(curated_only=self.settings.training_curated_only)
            if self.training_store is not None
            else []
        )
        feedback_records = self._feedback_training_examples()
        return manual_records + feedback_records, {
            "manual": len(manual_records),
            "feedback": len(feedback_records),
            "total": len(manual_records) + len(feedback_records),
        }

    async def _train_auxiliary_router_with_current_examples(self) -> dict:
        records, source_counts = self._router_training_records()
        result = await asyncio.to_thread(train_auxiliary_router_model, records, self.settings.training_model_path)
        if self.training_router is not None:
            self.training_router.reload()
        return {**result, "source_counts": source_counts}

    async def _try_auto_train_from_feedback(self, feedback_record: ResponseFeedbackRecord) -> dict:
        if self.training_store is None or self.training_router is None or self.feedback_store is None:
            return {"auto_trained": False, "reason": "training_unavailable"}
        if self._feedback_record_to_training_example(feedback_record) is None:
            return {"auto_trained": False, "reason": "feedback_without_training_signal"}
        try:
            result = await self._train_auxiliary_router_with_current_examples()
            return {
                "auto_trained": True,
                "source_counts": result.get("source_counts", {}),
                "router": self.training_router.status(),
            }
        except ValueError as exc:
            return {"auto_trained": False, "reason": str(exc)}
        except Exception as exc:
            self.error_log.log(
                "feedback_training",
                str(exc),
                context={"feedback_id": feedback_record.id, "turn_id": feedback_record.turn_id},
            )
            return {"auto_trained": False, "reason": str(exc)}

    async def submit_turn_feedback(
        self,
        session_id: str,
        turn_id: str,
        *,
        reaction: str,
        note_text: str = "",
        improved_answer_text: str = "",
    ) -> dict:
        if self.feedback_store is None:
            raise RuntimeError("Feedback de respostas desativado.")
        record = self.session_store.get(session_id)
        if record is None:
            raise KeyError(session_id)

        cleaned_turn_id = str(turn_id or "").strip()
        assistant_turn = None
        user_turn = None
        for index, turn in enumerate(record.turns):
            if turn.id != cleaned_turn_id:
                continue
            assistant_turn = turn
            for previous in reversed(record.turns[:index]):
                if previous.role == "user":
                    user_turn = previous
                    break
            break
        if assistant_turn is None or assistant_turn.role != "assistant":
            raise KeyError(cleaned_turn_id)

        query_text = user_turn.text if user_turn is not None else record.title
        feedback_record = self.feedback_store.save_feedback(
            session_id=record.id,
            turn_id=assistant_turn.id,
            query_text=query_text,
            answer_text=assistant_turn.text,
            reaction=reaction,
            note_text=note_text,
            improved_answer_text=improved_answer_text,
        )
        self.session_store.update_turn_feedback(
            record.id,
            assistant_turn.id,
            {
                "reaction": feedback_record.reaction,
                "note_text": feedback_record.note_text,
                "improved_answer_text": feedback_record.improved_answer_text,
                "updated_at": feedback_record.updated_at,
            },
        )
        training_update = await self._try_auto_train_from_feedback(feedback_record)
        return {
            "ok": True,
            "message": "Feedback salvo com sucesso.",
            "item": feedback_record.to_list_item(),
            "training": training_update,
        }

    def get_training_status(self) -> dict:
        counts = self.training_store.count_by_status() if self.training_store is not None else {"total": 0}
        router_status = self.training_router.status() if self.training_router is not None else {}
        feedback_training_examples = len(self._feedback_training_examples())
        return {
            "enabled": self.settings.training_enabled,
            "curated_only": self.settings.training_curated_only,
            "auto_use_trained_router": self.settings.training_auto_use_trained_router,
            "db_path": str(self.settings.training_db_path),
            "counts": counts,
            "feedback_training_examples": feedback_training_examples,
            "router": router_status,
        }

    async def train_auxiliary_router(self) -> dict:
        if self.training_store is None:
            raise RuntimeError("Treinamento auxiliar desativado.")
        try:
            result = await self._train_auxiliary_router_with_current_examples()
        except ValueError:
            raise
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc
        return {**result, "status": self.get_training_status()}

    async def upload_document(self, original_filename: str, content: bytes) -> dict:
        if self.document_store is None:
            raise RuntimeError("Biblioteca de documentos desativada.")
        try:
            record, created = self.document_store.import_pdf(original_filename, content)
        except ValueError:
            raise
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc
        return {
            "ok": True,
            "message": "PDF importado com sucesso." if created else "Esse PDF ja estava na biblioteca.",
            "item": record.to_list_item(),
        }

    async def reindex_document(self, document_id: str) -> dict:
        if self.document_store is None:
            raise RuntimeError("Biblioteca de documentos desativada.")
        try:
            record = self.document_store.reindex_document(document_id)
        except KeyError:
            raise
        except Exception as exc:
            failed = self.document_store.record_indexing_error(document_id, str(exc))
            return {
                "ok": False,
                "message": f"Falha ao reindexar o PDF: {exc}",
                "item": failed.to_list_item() if failed is not None else None,
            }
        return {"ok": True, "message": "PDF reindexado com sucesso.", "item": record.to_list_item()}

    async def delete_document(self, document_id: str) -> dict:
        if self.document_store is None:
            raise RuntimeError("Biblioteca de documentos desativada.")
        if not self.document_store.delete_document(document_id):
            raise KeyError(document_id)
        return {"ok": True, "message": "Documento removido com sucesso.", "id": document_id}

    async def list_plugins(self) -> list[dict]:
        return [descriptor.to_dict() for descriptor in self.plugin_registry.list_plugins()]

    async def set_plugin_enabled(self, plugin_id: str, enabled: bool) -> dict:
        descriptor = self.plugin_registry.set_enabled(plugin_id, enabled)
        return descriptor.to_dict()

    def get_performance_mode(self) -> dict:
        return self.settings.performance_status()

    def get_personality(self) -> dict:
        return self.settings.personality_status()

    async def set_personality(self, active_style: str, custom_instructions: str | None = None) -> dict:
        requested_style = str(active_style or "").strip().lower()
        if requested_style not in self.settings.personality_styles:
            raise ValueError(f"Estilo de personalidade desconhecido: {active_style}")
        save_personality_settings(self.settings, requested_style, custom_instructions)
        new_settings = load_settings(project_root=self.settings.project_root)
        self._apply_runtime_settings(new_settings)
        if hasattr(self.provider, "settings"):
            self.provider.settings = new_settings  # type: ignore[attr-defined]
        self.orchestrator = self._build_orchestrator()
        return {
            "ok": True,
            "message": f"Estilo {new_settings.personality_status()['active_label']} ativado.",
            "personality": self.get_personality(),
        }

    def log_client_error(self, source: str, message: str, context: dict | None = None) -> dict:
        entry = self.error_log.log(source or "client", message or "Erro sem mensagem.", context=context or {})
        return {"ok": True, "message": "Erro registrado.", "item": entry}

    def list_errors(self, limit: int = 100) -> dict:
        return self.error_log.list_recent(limit)

    def clear_errors(self, older_than_days: int | None = None) -> dict:
        result = self.error_log.clear(older_than_days=older_than_days)
        result["message"] = (
            f"Erros com mais de {older_than_days} dia(s) removidos."
            if older_than_days is not None
            else "Historico de erros limpo."
        )
        return result

    def get_system_metrics(self) -> dict:
        return self.system_monitor.snapshot()

    async def set_performance_mode(self, mode: str) -> dict:
        requested_mode = str(mode or "").strip().lower()
        if requested_mode not in self.settings.performance_modes:
            raise ValueError(f"Modo de desempenho desconhecido: {mode}")

        async with self._chat_lock:
            old_mode = self.settings.performance_active_mode
            was_loaded = bool(self.provider.status().get("loaded"))
            if requested_mode == old_mode:
                return {
                    "ok": True,
                    "message": f"Modo {self.settings.performance_modes[requested_mode].get('label', requested_mode)} ja esta ativo.",
                    "reloaded": False,
                    "performance": self.get_performance_mode(),
                    "provider": self.provider.status(),
                }

            new_settings = load_settings(project_root=self.settings.project_root, performance_mode=requested_mode)

            if was_loaded:
                unloaded, unload_message = await self.provider.unload()
                if not unloaded:
                    self.error_log.log(
                        "performance",
                        f"Falha ao desligar modelo antes de trocar modo: {unload_message}",
                        context={"from": old_mode, "to": requested_mode},
                    )
                    return {
                        "ok": False,
                        "message": f"Nao consegui trocar o modo porque o modelo nao desligou: {unload_message}",
                        "reloaded": False,
                        "performance": self.get_performance_mode(),
                        "provider": self.provider.status(),
                    }

            save_performance_mode(new_settings, requested_mode)
            self._apply_runtime_settings(new_settings)
            self._replace_provider_for_settings(new_settings)
            self.orchestrator = self._build_orchestrator()

            reloaded = False
            message = f"Modo {new_settings.performance_modes[requested_mode].get('label', requested_mode)} ativado."
            if was_loaded:
                reloaded = True
                loaded, load_message = await self.provider.ensure_loaded()
                if not loaded:
                    self.error_log.log(
                        "performance",
                        f"Falha ao recarregar modelo apos trocar modo: {load_message}",
                        context={"from": old_mode, "to": requested_mode},
                    )
                    return {
                        "ok": False,
                        "message": f"Modo salvo, mas nao consegui recarregar o modelo: {load_message}",
                        "reloaded": reloaded,
                        "performance": self.get_performance_mode(),
                        "provider": self.provider.status(),
                    }
                message = f"Modo {new_settings.performance_modes[requested_mode].get('label', requested_mode)} ativado e modelo recarregado."

            return {
                "ok": True,
                "message": message,
                "reloaded": reloaded,
                "performance": self.get_performance_mode(),
                "provider": self.provider.status(),
            }

    def _music_plugin_enabled(self) -> bool:
        return self.plugin_registry.is_enabled("music_media")

    def _music_library_roots(self) -> list[dict]:
        home = Path.home()
        roots: list[tuple[str, str, Path, bool]] = [
            ("saved_music", "Musicas salvas", self.settings.project_root / "musicas_salvas", True),
            ("playlists", "Playlists", self.settings.project_root / "playlists", True),
            ("project_music", "Projeto", self.settings.project_root, False),
        ]
        for label, candidate in (
            ("music_home", home / "Music"),
            ("music_home_pt", home / "Musicas"),
            ("music_home_ptb", home / "Músicas"),
        ):
            roots.append((label, "Musicas do notebook", candidate, False))

        payload: list[dict] = []
        seen_paths: set[str] = set()
        for root_id, display_name, folder, ensure_exists in roots:
            if ensure_exists:
                folder.mkdir(parents=True, exist_ok=True)
            resolved = folder.resolve()
            key = str(resolved).lower()
            if key in seen_paths:
                continue
            if not resolved.exists() and root_id not in {"saved_music", "playlists"}:
                continue
            seen_paths.add(key)
            payload.append(
                {
                    "id": root_id,
                    "label": display_name,
                    "path": str(resolved),
                    "exists": resolved.exists(),
                }
            )
        return payload

    def _resolve_music_library_path(self, raw_path: str | None) -> Path:
        if raw_path:
            target = Path(raw_path).expanduser()
            if not target.is_absolute():
                project_candidate = (self.settings.project_root / target).resolve()
                target = project_candidate if project_candidate.exists() else target.resolve()
            else:
                target = target.resolve()
            return target

        roots = self._music_library_roots()
        if roots:
            return Path(str(roots[0]["path"])).resolve()
        return self.settings.project_root.resolve()

    def _describe_music_library_entry(self, item: Path) -> dict | None:
        if item.is_dir():
            return {
                "name": item.name,
                "path": str(item),
                "kind": "directory",
                "is_dir": True,
                "extension": "",
            }

        suffix = item.suffix.lower()
        if suffix in AUDIO_LIBRARY_EXTENSIONS:
            return {
                "name": item.name,
                "path": str(item),
                "kind": "audio",
                "is_dir": False,
                "extension": suffix,
            }
        if suffix == ".txt":
            return {
                "name": item.name,
                "path": str(item),
                "kind": "playlist",
                "is_dir": False,
                "extension": suffix,
            }
        return None

    def get_current_music_audio_path(self) -> Path | None:
        getter = getattr(self.music_bridge, "get_current_audio_path", None)
        raw_path = getter() if callable(getter) else None
        if raw_path is None:
            raw_path = str(self.music_bridge.get_snapshot().get("file", "")).strip()
            if not raw_path:
                return None
        if not isinstance(raw_path, (str, os.PathLike)):
            return None

        resolved = Path(raw_path).expanduser()
        if not resolved.is_absolute():
            resolved = (self.settings.project_root / resolved).resolve()
        else:
            resolved = resolved.resolve()
        if not resolved.is_file() or resolved.suffix.lower() not in AUDIO_LIBRARY_EXTENSIONS:
            return None
        return resolved

    def _decorate_music_snapshot(self, snapshot: dict) -> dict:
        snapshot = dict(snapshot or {})
        snapshot["plugin_enabled"] = self._music_plugin_enabled()
        snapshot["bridge_available"] = bool(snapshot.get("bridge_available", self.music_bridge.is_available()))
        snapshot["command_examples"] = [
            "tocar legiao urbana tempo perdido",
            "adicionar queen bohemian rhapsody",
            "pular",
            "pausar",
            "continuar",
            "fila",
            "buscar parecida",
            "volume 50",
            "salvar musica atual",
        ]
        audio_path = self.get_current_music_audio_path()
        if audio_path is None:
            snapshot["browser_audio_available"] = False
            snapshot["browser_audio_url"] = ""
            snapshot["browser_audio_id"] = ""
        else:
            stat = audio_path.stat()
            audio_id = f"{stat.st_mtime_ns}-{stat.st_size}"
            snapshot["browser_audio_available"] = True
            snapshot["browser_audio_url"] = f"/music/current-audio?cache_key={audio_id}"
            snapshot["browser_audio_id"] = audio_id
        return snapshot

    async def get_music_status(self) -> dict:
        return self._decorate_music_snapshot(self.music_bridge.get_snapshot())

    async def browse_music_library(self, path: str | None = None) -> dict:
        roots = self._music_library_roots()
        selected = self._resolve_music_library_path(path)
        if not selected.exists():
            return {
                "ok": False,
                "message": "Nao encontrei essa pasta no notebook.",
                "roots": roots,
                "current_path": str(selected),
                "parent_path": str(selected.parent) if selected.parent != selected else "",
                "items": [],
            }
        if not selected.is_dir():
            return {
                "ok": False,
                "message": "O caminho informado nao e uma pasta.",
                "roots": roots,
                "current_path": str(selected),
                "parent_path": str(selected.parent) if selected.parent != selected else "",
                "items": [],
            }

        children = sorted(
            selected.iterdir(),
            key=lambda item: (not item.is_dir(), item.name.lower()),
        )
        items = [entry for child in children if (entry := self._describe_music_library_entry(child))]
        return {
            "ok": True,
            "message": "",
            "roots": roots,
            "current_path": str(selected),
            "parent_path": str(selected.parent) if selected.parent != selected else "",
            "items": items,
        }

    async def send_music_command(self, command: str) -> dict:
        if not self._music_plugin_enabled():
            return {
                "ok": False,
                "message": "O plugin music_media esta desativado. Ative-o no hub para usar comandos de musica.",
                "snapshot": await self.get_music_status(),
            }
        result = self.music_bridge.execute_command(command)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def remove_music_queue_item(self, item_id: str) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.remove_queue_item(item_id)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def reorder_music_queue(self, ordered_ids: list[str]) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.reorder_queue(ordered_ids)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def remove_music_download_job(self, job_id: str) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.remove_download_job(job_id)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def clear_music_downloads(self) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.clear_pending_downloads()
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def set_music_volume(self, percent: int) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.set_volume(percent)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def seek_music(self, position_ms: int) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.seek_to_ms(position_ms)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def enqueue_music_library_path(self, path: str, *, play_now: bool = False) -> dict:
        if not self._music_plugin_enabled():
            return {"ok": False, "message": "O plugin music_media esta desativado.", "snapshot": await self.get_music_status()}
        result = self.music_bridge.enqueue_local_path(path, play_now=play_now)
        return {"ok": result.ok, "message": result.message, "snapshot": self._decorate_music_snapshot(result.snapshot)}

    async def get_status(self) -> dict:
        sessions = self.session_store.list()
        local_url = f"http://127.0.0.1:{self.settings.api_port}/"
        lan_urls = [f"http://{address}:{self.settings.api_port}/" for address in _discover_lan_ipv4_addresses()]
        return {
            "api": {
                "host": self.settings.api_host,
                "port": self.settings.api_port,
                "local_url": local_url,
                "lan_urls": lan_urls,
                "firewall_hint": "Se outro computador nao abrir, libere o python.exe ou a porta 8765 no Windows Firewall.",
            },
            "provider": self.provider.status(),
            "performance": self.get_performance_mode(),
            "personality": self.get_personality(),
            "plugins": await self.list_plugins(),
            "music": await self.get_music_status(),
            "documents": {
                "count": len(self.document_store.list_documents()) if self.document_store is not None else 0,
            },
            "training": self.get_training_status(),
            "feedback": self.get_feedback_status(),
            "sessions": {
                "count": len(sessions),
                "last_session_id": sessions[0].id if sessions else "",
            },
        }

    async def enable_model(self) -> dict:
        ok, message = await self.provider.ensure_loaded()
        return {"ok": ok, "message": message, "provider": self.provider.status()}

    async def disable_model(self) -> dict:
        ok, message = await self.provider.unload()
        return {"ok": ok, "message": message, "provider": self.provider.status()}
