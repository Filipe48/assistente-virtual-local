from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


OrchestratorAction = Literal["direct_answer", "gather_evidence", "ask_clarification", "refuse"]


@dataclass(slots=True)
class ChatTurn:
    id: str
    role: Literal["user", "assistant"]
    text: str
    created_at: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    feedback: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SessionRecord:
    id: str
    title: str
    created_at: str
    updated_at: str
    turns: list[ChatTurn] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "turns": [turn.to_dict() for turn in self.turns],
        }


@dataclass(slots=True)
class PluginTask:
    id: str
    plugin_id: str
    query: str
    params: dict[str, Any] = field(default_factory=dict)
    critical: bool = False
    cache_ttl_s: int = 300

    def cache_key(self) -> str:
        return f"{self.plugin_id}:{self.query}:{self.params}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PluginResult:
    plugin_id: str
    ok: bool
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    sources: list[dict[str, Any]] = field(default_factory=list)
    temporal: bool = False
    errors: list[str] = field(default_factory=list)
    cached: bool = False
    direct_response: str = ""
    persistable: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EvidenceBundle:
    results: list[PluginResult] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    partial_failures: list[str] = field(default_factory=list)
    temporal: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "results": [result.to_dict() for result in self.results],
            "sources": list(self.sources),
            "partial_failures": list(self.partial_failures),
            "temporal": self.temporal,
        }


@dataclass(slots=True)
class OrchestratorDecision:
    action: OrchestratorAction
    reason: str
    needed_plugins: list[str]
    confidence: float
    deadline_ms: int
    final_generation_required: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ProviderResult:
    text: str
    model_name: str
    finish_reason: str = "stop"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ChatResult:
    session_id: str
    answer: str
    decision: OrchestratorDecision
    assistant_turn_id: str = ""
    sources: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cached: bool = False
    cache_origin: str = "live"
    trace: dict[str, Any] = field(default_factory=dict)
    provider_status: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "answer": self.answer,
            "decision": self.decision.to_dict(),
            "assistant_turn_id": self.assistant_turn_id,
            "sources": list(self.sources),
            "errors": list(self.errors),
            "cached": self.cached,
            "cache_origin": self.cache_origin,
            "trace": dict(self.trace),
            "provider_status": dict(self.provider_status),
        }


@dataclass(slots=True)
class PluginDescriptor:
    id: str
    display_name: str
    capabilities: list[str]
    enabled_by_default: bool
    safety_level: str
    kind: str
    enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
