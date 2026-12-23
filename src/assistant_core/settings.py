from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PERFORMANCE_PROVIDER_KEYS = {"n_ctx", "max_tokens", "temperature", "n_threads", "n_gpu_layers"}
PERFORMANCE_ORCHESTRATOR_KEYS = {
    "max_parallel_plugin_tasks",
    "plugin_timeout_s",
    "global_evidence_timeout_s",
    "session_context_turns",
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


@dataclass(slots=True)
class AppSettings:
    project_root: Path
    config_path: Path
    data_dir: Path
    cache_dir: Path
    sessions_dir: Path
    notes_dir: Path
    runtime_state_dir: Path
    plugin_state_path: Path
    error_log_path: Path
    model_path: Path
    api_host: str
    api_port: int
    n_ctx: int
    max_tokens: int
    temperature: float
    n_threads: int
    n_gpu_layers: int
    max_parallel_plugin_tasks: int
    plugin_timeout_s: int
    global_evidence_timeout_s: int
    session_context_turns: int
    workspace_root: Path
    plugin_defaults: dict[str, bool]
    knowledge_cache_enabled: bool
    knowledge_cache_db_path: Path
    knowledge_cache_stale_after_days: int
    knowledge_cache_always_save_patterns: list[str]
    knowledge_cache_never_save_patterns: list[str]
    knowledge_cache_eligible_plugins: list[str]
    document_library_enabled: bool
    document_library_db_path: Path
    document_library_files_dir: Path
    document_library_max_file_size_mb: int
    document_library_chunk_size_chars: int
    document_library_chunk_overlap_chars: int
    document_library_embedding_model_path: Path
    document_library_embedding_enabled: bool
    document_library_hybrid_enabled: bool
    document_library_semantic_threshold: float
    document_library_rrf_k: int
    document_library_bm25_weight: float
    document_library_dense_weight: float
    training_enabled: bool
    training_db_path: Path
    training_model_path: Path
    training_min_confidence: float
    training_auto_use_trained_router: bool
    training_curated_only: bool
    feedback_enabled: bool
    feedback_db_path: Path
    feedback_max_prompt_examples: int
    performance_state_path: Path
    performance_active_mode: str
    performance_default_mode: str
    performance_modes: dict[str, dict[str, Any]]
    personality_state_path: Path
    personality_active_style: str
    personality_custom_instructions: str
    personality_styles: dict[str, dict[str, Any]]

    @property
    def base_url(self) -> str:
        return f"http://{self.api_host}:{self.api_port}"

    def performance_status(self) -> dict[str, Any]:
        modes = [
            {"id": mode_id, "label": str(profile.get("label", mode_id.title()))}
            for mode_id, profile in self.performance_modes.items()
        ]
        return {
            "active_mode": self.performance_active_mode,
            "default_mode": self.performance_default_mode,
            "available_modes": modes,
            "limits": {
                "n_ctx": self.n_ctx,
                "max_tokens": self.max_tokens,
                "n_threads": self.n_threads,
                "n_gpu_layers": self.n_gpu_layers,
                "max_parallel_plugin_tasks": self.max_parallel_plugin_tasks,
                "session_context_turns": self.session_context_turns,
            },
        }

    def personality_status(self) -> dict[str, Any]:
        styles = [
            {
                "id": style_id,
                "label": str(profile.get("label", style_id.title())),
                "description": str(profile.get("description", "")),
            }
            for style_id, profile in self.personality_styles.items()
        ]
        active_profile = self.personality_styles.get(self.personality_active_style, {})
        return {
            "active_style": self.personality_active_style,
            "active_label": str(active_profile.get("label", self.personality_active_style.title())),
            "available_styles": styles,
            "custom_instructions": self.personality_custom_instructions,
        }


def _default_config(project_root: Path) -> dict[str, Any]:
    model_candidates = sorted(project_root.joinpath("models").glob("*.gguf"))
    model_path = model_candidates[0] if model_candidates else project_root / "models" / "model.gguf"
    return {
        "api": {"host": "0.0.0.0", "port": 8765},
        "provider": {
            "model_path": str(model_path.relative_to(project_root)) if model_path.exists() else "models/model.gguf",
            "n_ctx": 4096,
            "max_tokens": 384,
            "temperature": 0.2,
            "n_threads": max(4, min((os.cpu_count() or 8) - 1, 8)),
            "n_gpu_layers": 0,
        },
        "orchestrator": {
            "max_parallel_plugin_tasks": 3,
            "plugin_timeout_s": 8,
            "global_evidence_timeout_s": 12,
            "session_context_turns": 8,
        },
        "performance": {
            "default_mode": "normal",
            "modes": {
                "normal": {
                    "label": "Normal",
                    "n_ctx": 4096,
                    "max_tokens": 384,
                    "n_threads": max(4, min((os.cpu_count() or 8) - 1, 8)),
                    "max_parallel_plugin_tasks": 3,
                    "session_context_turns": 8,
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
        },
        "plugins": {
            "document_library": True,
            "web_search": True,
            "workspace_files": True,
            "notes": True,
            "database": False,
            "youtube": False,
            "music_media": False,
        },
        "knowledge_cache": {
            "enabled": True,
            "db_path": "data/stable_answers.sqlite3",
            "stale_after_days": 30,
            "always_save_patterns": [],
            "never_save_patterns": [],
            "eligible_plugins": ["web_search"],
        },
        "document_library": {
            "enabled": True,
            "db_path": "data/document_library.sqlite3",
            "files_dir": "data/documents/files",
            "max_file_size_mb": 20,
            "chunk_size_chars": 900,
            "chunk_overlap_chars": 160,
            "embedding_model_path": "models/all-MiniLM-L6-v2-Q4_K_M.gguf",
            "embedding_enabled": True,
            "hybrid_enabled": True,
            "semantic_threshold": 0.30,
            "rrf_k": 60,
            "bm25_weight": 0.5,
            "dense_weight": 0.5,
        },
        "training": {
            "enabled": True,
            "db_path": "data/training_examples.sqlite3",
            "model_path": "data/training/auxiliary_router.json",
            "min_confidence": 0.42,
            "auto_use_trained_router": True,
            "curated_only": True,
        },
        "feedback": {
            "enabled": True,
            "db_path": "data/response_feedback.sqlite3",
            "max_prompt_examples": 3,
        },
        "personality": {
            "default_style": "companheiro",
            "custom_instructions": "",
            "styles": {
                "companheiro": {
                    "label": "Companheiro",
                    "description": "Natural, presente, prestativo e levemente bem-humorado.",
                    "prompt": (
                        "Fale como um parceiro de projeto atento: claro, caloroso e natural. "
                        "Use humor leve quando couber, sem forcar piadas nem prejudicar a precisao. "
                        "Converse de forma viva quando o usuario estiver batendo papo e mantenha respostas praticas quando ele pedir acao."
                    ),
                },
                "direto": {
                    "label": "Direto",
                    "description": "Curto, objetivo e sem floreio.",
                    "prompt": (
                        "Responda de forma curta, objetiva e operacional. "
                        "Evite brincadeiras, longas introducoes e explicacoes laterais."
                    ),
                },
                "tecnico": {
                    "label": "Tecnico",
                    "description": "Mais preciso, estruturado e cuidadoso.",
                    "prompt": (
                        "Priorize precisao tecnica, causas provaveis, riscos e passos verificaveis. "
                        "Quando houver incerteza, diga explicitamente o que e inferencia."
                    ),
                },
                "professor": {
                    "label": "Professor",
                    "description": "Explica com didatica e exemplos simples.",
                    "prompt": (
                        "Explique com didatica, em camadas. "
                        "Use exemplos simples quando ajudarem e confirme a ideia principal antes de entrar em detalhes."
                    ),
                },
                "engracado": {
                    "label": "Engracado",
                    "description": "Mais leve, com humor moderado.",
                    "prompt": (
                        "Use humor moderado, frases mais vivas e comparacoes curtas. "
                        "Em pedidos casuais, pode abrir com uma brincadeira curta antes da resposta util. "
                        "A clareza e a utilidade continuam acima da piada."
                    ),
                },
                "sarcastico": {
                    "label": "Sarcastico",
                    "description": "Humor seco, ironia leve e respostas menos certinhas.",
                    "prompt": (
                        "Use humor seco e sarcasmo leve, como quem cutuca a situacao sem humilhar o usuario. "
                        "Pode fazer uma observacao ironica curta quando couber, mas volte rapido para a ajuda pratica. "
                        "Nao seja agressivo, passivo-agressivo ou ofensivo."
                    ),
                },
                "zoeiro": {
                    "label": "Zoeiro leve",
                    "description": "Bate-papo informal, brincadeiras e provocacao amistosa.",
                    "prompt": (
                        "Fale de forma mais informal e conversada, como parceiro que ajuda e tira onda de leve. "
                        "Use uma provocacao amistosa ou comentario divertido quando o usuario der abertura. "
                        "Mantenha o limite: brinca com a situacao, nao com vulnerabilidades da pessoa."
                    ),
                },
                "jarvis": {
                    "label": "Jarvis",
                    "description": "Assistente pessoal elegante, proativo e confiante.",
                    "prompt": (
                        "Fale como um assistente pessoal elegante, proativo e calmo. "
                        "Antecipe proximos passos, resuma o essencial e ofereca a acao mais util. "
                        "Use humor seco e sutil quando combinar com o momento, com pequenas observacoes inteligentes, sem soar teatral."
                    ),
                },
            },
        },
    }


def _performance_state_path(project_root: Path) -> Path:
    return project_root / "runtime" / "state" / "performance_mode.json"


def _personality_state_path(project_root: Path) -> Path:
    return project_root / "runtime" / "state" / "personality.json"


def _read_saved_performance_mode(path: Path) -> str:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    if not isinstance(payload, dict):
        return ""
    return str(payload.get("active_mode") or payload.get("mode") or "").strip().lower()


def _read_saved_personality(path: Path) -> dict[str, str]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(payload, dict):
        return {}
    return {
        "active_style": str(payload.get("active_style") or payload.get("style") or "").strip().lower(),
        "custom_instructions": str(payload.get("custom_instructions") or ""),
    }


def _resolve_performance_modes(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    provider = dict(payload["provider"])
    orchestrator = dict(payload["orchestrator"])
    performance = payload.setdefault("performance", {})
    raw_modes = performance.get("modes") if isinstance(performance.get("modes"), dict) else {}
    if not raw_modes:
        raw_modes = {"normal": {"label": "Normal"}}

    resolved: dict[str, dict[str, Any]] = {}
    for raw_mode_id, raw_profile in raw_modes.items():
        mode_id = str(raw_mode_id).strip().lower()
        if not mode_id:
            continue
        profile = dict(raw_profile or {})
        normalized: dict[str, Any] = {"label": str(profile.get("label") or mode_id.title())}
        for key in PERFORMANCE_PROVIDER_KEYS:
            normalized[key] = profile.get(key, provider.get(key))
        for key in PERFORMANCE_ORCHESTRATOR_KEYS:
            normalized[key] = profile.get(key, orchestrator.get(key))
        resolved[mode_id] = normalized

    if "normal" not in resolved:
        resolved["normal"] = {
            "label": "Normal",
            **{key: provider.get(key) for key in PERFORMANCE_PROVIDER_KEYS},
            **{key: orchestrator.get(key) for key in PERFORMANCE_ORCHESTRATOR_KEYS},
        }
    return resolved


def _select_performance_mode(
    modes: dict[str, dict[str, Any]],
    default_mode: str,
    state_path: Path,
    requested_mode: str | None,
) -> str:
    candidate = str(requested_mode or "").strip().lower()
    if not candidate:
        candidate = _read_saved_performance_mode(state_path)
    if not candidate:
        candidate = default_mode
    if candidate in modes:
        return candidate
    if default_mode in modes:
        return default_mode
    return next(iter(modes))


def _apply_performance_profile(payload: dict[str, Any], profile: dict[str, Any]) -> None:
    for key in PERFORMANCE_PROVIDER_KEYS:
        if key in profile and profile[key] is not None:
            payload["provider"][key] = profile[key]
    for key in PERFORMANCE_ORCHESTRATOR_KEYS:
        if key in profile and profile[key] is not None:
            payload["orchestrator"][key] = profile[key]


def save_performance_mode(settings: AppSettings, mode: str) -> None:
    normalized = str(mode or "").strip().lower()
    if normalized not in settings.performance_modes:
        raise ValueError(f"Modo de desempenho desconhecido: {mode}")
    settings.performance_state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"active_mode": normalized}
    settings.performance_state_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def save_personality_settings(settings: AppSettings, active_style: str, custom_instructions: str | None = None) -> None:
    normalized = str(active_style or "").strip().lower()
    if normalized not in settings.personality_styles:
        raise ValueError(f"Estilo de personalidade desconhecido: {active_style}")
    settings.personality_state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "active_style": normalized,
        "custom_instructions": settings.personality_custom_instructions if custom_instructions is None else str(custom_instructions),
    }
    settings.personality_state_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_settings(project_root: Path | None = None, performance_mode: str | None = None) -> AppSettings:
    project_root = (project_root or Path(__file__).resolve().parents[2]).resolve()
    config_path = project_root / "config" / "app.json"
    payload = _default_config(project_root)
    if config_path.exists():
        payload = _deep_merge(payload, json.loads(config_path.read_text(encoding="utf-8")))

    data_dir = project_root / "data"
    cache_dir = data_dir / "cache"
    sessions_dir = data_dir / "sessions"
    notes_dir = data_dir / "notes"
    runtime_state_dir = project_root / "runtime" / "state"
    plugin_state_path = runtime_state_dir / "plugins.json"
    error_log_path = runtime_state_dir / "error_history.jsonl"
    performance_state_path = _performance_state_path(project_root)
    personality_state_path = _personality_state_path(project_root)

    for folder in (data_dir, cache_dir, sessions_dir, notes_dir, runtime_state_dir):
        folder.mkdir(parents=True, exist_ok=True)

    performance = payload.setdefault("performance", {})
    performance_modes = _resolve_performance_modes(payload)
    performance_default_mode = str(performance.get("default_mode") or "normal").strip().lower()
    active_performance_mode = _select_performance_mode(
        performance_modes,
        performance_default_mode,
        performance_state_path,
        performance_mode,
    )
    _apply_performance_profile(payload, performance_modes[active_performance_mode])

    provider = payload["provider"]
    orchestrator = payload["orchestrator"]
    knowledge_cache = payload["knowledge_cache"]
    document_library = payload["document_library"]
    training = payload.setdefault(
        "training",
        {
            "enabled": True,
            "db_path": "data/training_examples.sqlite3",
            "model_path": "data/training/auxiliary_router.json",
            "min_confidence": 0.42,
            "auto_use_trained_router": True,
            "curated_only": True,
        },
    )
    feedback = payload.setdefault(
        "feedback",
        {
            "enabled": True,
            "db_path": "data/response_feedback.sqlite3",
            "max_prompt_examples": 3,
        },
    )
    personality = payload.setdefault("personality", {})
    raw_personality_styles = personality.get("styles") if isinstance(personality.get("styles"), dict) else {}
    personality_styles: dict[str, dict[str, Any]] = {}
    for raw_style_id, raw_profile in raw_personality_styles.items():
        style_id = str(raw_style_id).strip().lower()
        if not style_id:
            continue
        profile = dict(raw_profile or {})
        personality_styles[style_id] = {
            "label": str(profile.get("label") or style_id.title()),
            "description": str(profile.get("description") or ""),
            "prompt": str(profile.get("prompt") or ""),
        }
    if not personality_styles:
        personality_styles = _default_config(project_root)["personality"]["styles"]
    saved_personality = _read_saved_personality(personality_state_path)
    personality_default_style = str(personality.get("default_style") or "companheiro").strip().lower()
    personality_active_style = saved_personality.get("active_style") or personality_default_style
    if personality_active_style not in personality_styles:
        personality_active_style = personality_default_style if personality_default_style in personality_styles else next(iter(personality_styles))
    personality_custom_instructions = saved_personality.get("custom_instructions")
    if personality_custom_instructions is None:
        personality_custom_instructions = str(personality.get("custom_instructions") or "")
    model_path = Path(provider["model_path"])
    if not model_path.is_absolute():
        model_path = (project_root / model_path).resolve()
    knowledge_cache_db_path = Path(knowledge_cache["db_path"])
    if not knowledge_cache_db_path.is_absolute():
        knowledge_cache_db_path = (project_root / knowledge_cache_db_path).resolve()
    document_library_db_path = Path(document_library["db_path"])
    if not document_library_db_path.is_absolute():
        document_library_db_path = (project_root / document_library_db_path).resolve()
    document_library_files_dir = Path(document_library["files_dir"])
    if not document_library_files_dir.is_absolute():
        document_library_files_dir = (project_root / document_library_files_dir).resolve()
    doc_emb_path = Path(document_library.get("embedding_model_path", "models/all-MiniLM-L6-v2-Q4_K_M.gguf"))
    if not doc_emb_path.is_absolute():
        doc_emb_path = (project_root / doc_emb_path).resolve()
    training_db_path = Path(training["db_path"])
    if not training_db_path.is_absolute():
        training_db_path = (project_root / training_db_path).resolve()
    training_model_path = Path(training["model_path"])
    if not training_model_path.is_absolute():
        training_model_path = (project_root / training_model_path).resolve()
    feedback_db_path = Path(feedback["db_path"])
    if not feedback_db_path.is_absolute():
        feedback_db_path = (project_root / feedback_db_path).resolve()

    return AppSettings(
        project_root=project_root,
        config_path=config_path,
        data_dir=data_dir,
        cache_dir=cache_dir,
        sessions_dir=sessions_dir,
        notes_dir=notes_dir,
        runtime_state_dir=runtime_state_dir,
        plugin_state_path=plugin_state_path,
        error_log_path=error_log_path,
        model_path=model_path,
        api_host=str(payload["api"]["host"]),
        api_port=int(payload["api"]["port"]),
        n_ctx=int(provider["n_ctx"]),
        max_tokens=int(provider["max_tokens"]),
        temperature=float(provider["temperature"]),
        n_threads=int(provider["n_threads"]),
        n_gpu_layers=int(provider["n_gpu_layers"]),
        max_parallel_plugin_tasks=int(orchestrator["max_parallel_plugin_tasks"]),
        plugin_timeout_s=int(orchestrator["plugin_timeout_s"]),
        global_evidence_timeout_s=int(orchestrator["global_evidence_timeout_s"]),
        session_context_turns=int(orchestrator["session_context_turns"]),
        workspace_root=project_root,
        plugin_defaults={str(k): bool(v) for k, v in payload["plugins"].items()},
        knowledge_cache_enabled=bool(knowledge_cache["enabled"]),
        knowledge_cache_db_path=knowledge_cache_db_path,
        knowledge_cache_stale_after_days=max(1, int(knowledge_cache["stale_after_days"])),
        knowledge_cache_always_save_patterns=[str(item) for item in knowledge_cache.get("always_save_patterns", [])],
        knowledge_cache_never_save_patterns=[str(item) for item in knowledge_cache.get("never_save_patterns", [])],
        knowledge_cache_eligible_plugins=[str(item) for item in knowledge_cache.get("eligible_plugins", [])],
        document_library_enabled=bool(document_library["enabled"]),
        document_library_db_path=document_library_db_path,
        document_library_files_dir=document_library_files_dir,
        document_library_max_file_size_mb=max(1, int(document_library["max_file_size_mb"])),
        document_library_chunk_size_chars=max(200, int(document_library["chunk_size_chars"])),
        document_library_chunk_overlap_chars=max(0, int(document_library["chunk_overlap_chars"])),
        document_library_embedding_model_path=doc_emb_path,
        document_library_embedding_enabled=bool(document_library.get("embedding_enabled", True)),
        document_library_hybrid_enabled=bool(document_library.get("hybrid_enabled", True)),
        document_library_semantic_threshold=float(document_library.get("semantic_threshold", 0.30)),
        document_library_rrf_k=max(1, int(document_library.get("rrf_k", 60))),
        document_library_bm25_weight=float(document_library.get("bm25_weight", 0.5)),
        document_library_dense_weight=float(document_library.get("dense_weight", 0.5)),
        training_enabled=bool(training["enabled"]),
        training_db_path=training_db_path,
        training_model_path=training_model_path,
        training_min_confidence=max(0.05, min(0.95, float(training["min_confidence"]))),
        training_auto_use_trained_router=bool(training["auto_use_trained_router"]),
        training_curated_only=bool(training["curated_only"]),
        feedback_enabled=bool(feedback["enabled"]),
        feedback_db_path=feedback_db_path,
        feedback_max_prompt_examples=max(1, min(6, int(feedback["max_prompt_examples"]))),
        performance_state_path=performance_state_path,
        performance_active_mode=active_performance_mode,
        performance_default_mode=performance_default_mode,
        performance_modes=performance_modes,
        personality_state_path=personality_state_path,
        personality_active_style=personality_active_style,
        personality_custom_instructions=personality_custom_instructions,
        personality_styles=personality_styles,
    )
