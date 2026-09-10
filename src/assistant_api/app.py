from __future__ import annotations

import json
import mimetypes
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from assistant_api.models import (
    ChatMessageRequest,
    DiagnosticErrorRequest,
    ExplainRequest,
    MusicCommandRequest,
    MusicDownloadJobRequest,
    MusicLibraryEnqueueRequest,
    MusicItemRequest,
    MusicQueueReorderRequest,
    MusicSeekRequest,
    MusicVolumeRequest,
    PerformanceModeRequest,
    PersonalityRequest,
    PluginToggleRequest,
    SessionStartRequest,
    TurnFeedbackRequest,
    TrainingExampleRequest,
)
from assistant_core.service import AssistantApplication


def create_app(service: AssistantApplication | None = None) -> FastAPI:
    app = FastAPI(title="Assistente Orquestrador", version="1.0.0")
    app.state.service = service or AssistantApplication()
    web_root = Path(__file__).resolve().parents[2] / "apps" / "web"
    app.mount("/static", StaticFiles(directory=web_root), name="static")

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.get("/", include_in_schema=False)
    async def pwa_index() -> FileResponse:
        return FileResponse(web_root / "index.html")

    @app.get("/manifest.webmanifest", include_in_schema=False)
    async def pwa_manifest() -> FileResponse:
        return FileResponse(web_root / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/sw.js", include_in_schema=False)
    async def pwa_service_worker() -> FileResponse:
        return FileResponse(web_root / "service-worker.js", media_type="application/javascript")

    @app.get("/status")
    async def status() -> dict:
        return await app.state.service.get_status()

    @app.post("/model/enable")
    async def enable_model() -> dict:
        return await app.state.service.enable_model()

    @app.post("/model/disable")
    async def disable_model() -> dict:
        return await app.state.service.disable_model()

    @app.get("/performance/mode")
    async def performance_mode() -> dict:
        return app.state.service.get_performance_mode()

    @app.post("/performance/mode")
    async def set_performance_mode(payload: PerformanceModeRequest) -> dict:
        try:
            return await app.state.service.set_performance_mode(payload.mode)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/diagnostics/errors")
    async def diagnostics_errors(limit: int = Query(default=100, ge=1, le=500)) -> dict:
        return app.state.service.list_errors(limit)

    @app.post("/diagnostics/errors")
    async def diagnostics_log_error(payload: DiagnosticErrorRequest) -> dict:
        return app.state.service.log_client_error(payload.source, payload.message, payload.context)

    @app.delete("/diagnostics/errors")
    async def diagnostics_clear_errors(older_than_days: int | None = Query(default=None, ge=0, le=3650)) -> dict:
        return app.state.service.clear_errors(older_than_days)

    @app.get("/diagnostics/system")
    async def diagnostics_system() -> dict:
        return app.state.service.get_system_metrics()

    @app.get("/personality")
    async def personality() -> dict:
        return app.state.service.get_personality()

    @app.post("/personality")
    async def set_personality(payload: PersonalityRequest) -> dict:
        try:
            return await app.state.service.set_personality(payload.active_style, payload.custom_instructions)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/session/start")
    async def start_session(payload: SessionStartRequest) -> dict:
        return await app.state.service.start_session(payload.title)

    @app.get("/session/list")
    async def list_sessions() -> list[dict]:
        return await app.state.service.list_sessions()

    @app.get("/session/{session_id}")
    async def get_session(session_id: str) -> dict:
        return await app.state.service.get_session(session_id)

    @app.delete("/session/{session_id}")
    async def delete_session(session_id: str) -> dict:
        try:
            return await app.state.service.delete_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Sessao nao encontrada.") from exc

    @app.post("/chat/message")
    async def chat_message(payload: ChatMessageRequest) -> dict:
        return await app.state.service.chat(payload.session_id, payload.message)

    @app.post("/chat/stream")
    async def chat_stream(payload: ChatMessageRequest) -> StreamingResponse:
        async def event_generator():
            async for item in app.state.service.chat_stream(payload.session_id, payload.message):
                event_type = item.get("type", "message")
                data_str = json.dumps(item.get("data", {}), ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data_str}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/session/{session_id}/turns/{turn_id}/feedback")
    async def session_turn_feedback(session_id: str, turn_id: str, payload: TurnFeedbackRequest) -> dict:
        try:
            return await app.state.service.submit_turn_feedback(
                session_id,
                turn_id,
                reaction=payload.reaction,
                note_text=payload.note_text,
                improved_answer_text=payload.improved_answer_text,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Sessao ou resposta nao encontrada.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/knowledge/entries")
    async def knowledge_entries(query: str = "") -> dict:
        return await app.state.service.list_knowledge_entries(query)

    @app.post("/knowledge/entries/{entry_id}/refresh")
    async def knowledge_refresh(entry_id: str) -> dict:
        try:
            return await app.state.service.refresh_knowledge_entry(entry_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Entrada nao encontrada.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.delete("/knowledge/entries/{entry_id}")
    async def knowledge_delete(entry_id: str) -> dict:
        try:
            return await app.state.service.delete_knowledge_entry(entry_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Entrada nao encontrada.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/documents")
    async def documents() -> dict:
        return await app.state.service.list_documents()

    @app.post("/documents/upload")
    async def documents_upload(file: UploadFile = File(...)) -> dict:
        try:
            content = await file.read()
            return await app.state.service.upload_document(file.filename or "documento.pdf", content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.post("/documents/{document_id}/reindex")
    async def documents_reindex(document_id: str) -> dict:
        try:
            return await app.state.service.reindex_document(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Documento nao encontrado.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.delete("/documents/{document_id}")
    async def documents_delete(document_id: str) -> dict:
        try:
            return await app.state.service.delete_document(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Documento nao encontrado.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/training/examples")
    async def training_examples(query: str = "", status: str = "") -> dict:
        return await app.state.service.list_training_examples(query=query, status=status)

    @app.post("/training/examples")
    async def training_examples_create(payload: TrainingExampleRequest) -> dict:
        try:
            return await app.state.service.add_training_example(
                query=payload.query,
                ideal_answer=payload.ideal_answer,
                expected_action=payload.expected_action,
                expected_plugins=payload.expected_plugins,
                expected_flags=payload.expected_flags,
                style_tags=payload.style_tags,
                risk_tags=payload.risk_tags,
                quality_tags=payload.quality_tags,
                status=payload.status,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.delete("/training/examples/{example_id}")
    async def training_examples_delete(example_id: str) -> dict:
        try:
            return await app.state.service.delete_training_example(example_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Exemplo de treino nao encontrado.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/training/model/train")
    async def training_model_train() -> dict:
        try:
            return await app.state.service.train_auxiliary_router()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/training/model/status")
    async def training_model_status() -> dict:
        return app.state.service.get_training_status()

    @app.get("/music/status")
    async def music_status() -> dict:
        return await app.state.service.get_music_status()

    @app.get("/music/current-audio")
    async def music_current_audio() -> FileResponse:
        path = app.state.service.get_current_music_audio_path()
        if path is None:
            raise HTTPException(status_code=404, detail="Nenhuma faixa atual disponivel para tocar no navegador.")
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path, media_type=media_type)

    @app.get("/music/library")
    async def music_library(path: str | None = None) -> dict:
        return await app.state.service.browse_music_library(path)

    @app.post("/music/command")
    async def music_command(payload: MusicCommandRequest) -> dict:
        return await app.state.service.send_music_command(payload.command)

    @app.post("/music/library/enqueue")
    async def music_library_enqueue(payload: MusicLibraryEnqueueRequest) -> dict:
        return await app.state.service.enqueue_music_library_path(payload.path, play_now=payload.play_now)

    @app.post("/music/queue/remove")
    async def music_queue_remove(payload: MusicItemRequest) -> dict:
        return await app.state.service.remove_music_queue_item(payload.item_id)

    @app.post("/music/queue/reorder")
    async def music_queue_reorder(payload: MusicQueueReorderRequest) -> dict:
        return await app.state.service.reorder_music_queue(payload.ordered_ids)

    @app.post("/music/downloads/remove")
    async def music_download_remove(payload: MusicDownloadJobRequest) -> dict:
        return await app.state.service.remove_music_download_job(payload.job_id)

    @app.post("/music/downloads/clear")
    async def music_download_clear() -> dict:
        return await app.state.service.clear_music_downloads()

    @app.post("/music/volume")
    async def music_volume(payload: MusicVolumeRequest) -> dict:
        return await app.state.service.set_music_volume(payload.percent)

    @app.post("/music/seek")
    async def music_seek(payload: MusicSeekRequest) -> dict:
        return await app.state.service.seek_music(payload.position_ms)

    @app.get("/plugins")
    async def list_plugins() -> list[dict]:
        return await app.state.service.list_plugins()

    @app.post("/plugins/{plugin_id}/enable")
    async def enable_plugin(plugin_id: str, payload: PluginToggleRequest) -> dict:
        try:
            return await app.state.service.set_plugin_enabled(plugin_id, payload.enabled)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Plugin nao encontrado.") from exc

    @app.post("/plugins/{plugin_id}/disable")
    async def disable_plugin(plugin_id: str) -> dict:
        try:
            return await app.state.service.set_plugin_enabled(plugin_id, False)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Plugin nao encontrado.") from exc

    @app.post("/orchestrator/explain")
    async def explain(payload: ExplainRequest) -> dict:
        return await app.state.service.explain_orchestration(payload.session_id, payload.message)

    return app
