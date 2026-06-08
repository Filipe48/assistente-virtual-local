from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from assistant_core.training_store import TrainingExampleRecord
from assistant_core.types import OrchestratorAction
from assistant_core.utils import normalize_text, tokenize


AUXILIARY_ROUTER_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _char_grams(text: str, size: int = 3) -> list[str]:
    compact = normalize_text(text).replace(" ", "_")
    if len(compact) <= size:
        return [compact] if compact else []
    return [compact[index : index + size] for index in range(0, len(compact) - size + 1)]


def _dice(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return (2.0 * len(left & right)) / max(1, len(left) + len(right))


def _overlap(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / max(1, min(len(left), len(right)))


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / max(1, len(left | right))


def _weighted_choice(scores: dict[str, float], fallback: str) -> tuple[str, float]:
    if not scores:
        return fallback, 0.0
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    top_label, top_score = ordered[0]
    total = sum(max(0.0, score) for _label, score in ordered) or 1.0
    return top_label, max(0.0, min(1.0, top_score / total))


def _unique_weighted(values: dict[str, float], *, minimum: float) -> list[str]:
    return [label for label, score in sorted(values.items(), key=lambda item: item[1], reverse=True) if score >= minimum]


@dataclass(slots=True)
class RouterPrediction:
    action: OrchestratorAction
    needed_plugins: list[str]
    confidence: float
    flags: list[str]
    style_tags: list[str]
    matched_examples: list[dict[str, Any]]
    model_version: int
    trained_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _record_to_model_example(record: TrainingExampleRecord) -> dict[str, Any]:
    normalized = normalize_text(record.query)
    tokens = tokenize(normalized)
    grams = _char_grams(normalized)
    return {
        "id": record.id,
        "query": record.query,
        "normalized_query": normalized,
        "tokens": tokens,
        "grams": grams,
        "expected_action": record.expected_action,
        "expected_plugins": list(record.expected_plugins),
        "expected_flags": list(record.expected_flags),
        "style_tags": list(record.style_tags),
        "risk_tags": list(record.risk_tags),
        "quality_tags": list(record.quality_tags),
    }


def train_auxiliary_router_model(records: list[TrainingExampleRecord], model_path: Path) -> dict[str, Any]:
    curated = [record for record in records if record.status == "curated"]
    if not curated:
        raise ValueError("Nao ha exemplos curados suficientes para treinar o roteador auxiliar.")

    examples = [_record_to_model_example(record) for record in curated]
    labels = sorted({str(example["expected_action"]) for example in examples})
    plugins = sorted({plugin for example in examples for plugin in example["expected_plugins"]})
    flags = sorted({flag for example in examples for flag in example["expected_flags"]})
    styles = sorted({tag for example in examples for tag in example["style_tags"]})
    payload = {
        "version": AUXILIARY_ROUTER_VERSION,
        "trained_at": _now_iso(),
        "example_count": len(examples),
        "labels": labels,
        "plugins": plugins,
        "flags": flags,
        "style_tags": styles,
        "examples": examples,
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "message": f"Roteador auxiliar treinado com {len(examples)} exemplo(s) curado(s).",
        "model": {
            "exists": True,
            "path": str(model_path),
            "version": AUXILIARY_ROUTER_VERSION,
            "trained_at": payload["trained_at"],
            "example_count": len(examples),
            "labels": labels,
            "plugins": plugins,
            "flags": flags,
            "style_tags": styles,
        },
    }


class AuxiliaryTrainingRouter:
    def __init__(self, model_path: Path, *, min_confidence: float = 0.42, enabled: bool = True) -> None:
        self.model_path = model_path
        self.min_confidence = max(0.05, min(0.95, float(min_confidence)))
        self.enabled = enabled
        self._loaded_mtime_ns = 0
        self._model: dict[str, Any] | None = None
        self._last_trace: dict[str, Any] = {}

    def last_trace(self) -> dict[str, Any]:
        return dict(self._last_trace)

    def reload(self) -> dict[str, Any]:
        self._model = None
        self._loaded_mtime_ns = 0
        self._load_model()
        return self.status()

    def _load_model(self) -> dict[str, Any] | None:
        if not self.model_path.exists():
            self._model = None
            self._loaded_mtime_ns = 0
            return None
        stat = self.model_path.stat()
        if self._model is not None and self._loaded_mtime_ns == stat.st_mtime_ns:
            return self._model
        try:
            payload = json.loads(self.model_path.read_text(encoding="utf-8"))
        except Exception as exc:
            self._last_trace = {"trained_router_error": str(exc), "trained_router_used": False}
            self._model = None
            self._loaded_mtime_ns = stat.st_mtime_ns
            return None
        if not isinstance(payload, dict) or not isinstance(payload.get("examples"), list):
            self._model = None
            self._loaded_mtime_ns = stat.st_mtime_ns
            return None
        self._model = payload
        self._loaded_mtime_ns = stat.st_mtime_ns
        return self._model

    def status(self) -> dict[str, Any]:
        model = self._load_model()
        return {
            "enabled": self.enabled,
            "auto_use_trained_router": self.enabled,
            "model_exists": self.model_path.exists(),
            "model_path": str(self.model_path),
            "min_confidence": self.min_confidence,
            "version": int(model.get("version", 0)) if isinstance(model, dict) else 0,
            "trained_at": str(model.get("trained_at", "")) if isinstance(model, dict) else "",
            "example_count": int(model.get("example_count", 0)) if isinstance(model, dict) else 0,
            "labels": list(model.get("labels", [])) if isinstance(model, dict) else [],
            "plugins": list(model.get("plugins", [])) if isinstance(model, dict) else [],
            "flags": list(model.get("flags", [])) if isinstance(model, dict) else [],
            "style_tags": list(model.get("style_tags", [])) if isinstance(model, dict) else [],
        }

    def predict(self, text: str, *, enabled_plugins: set[str] | None = None) -> RouterPrediction | None:
        self._last_trace = {"trained_router_used": False}
        if not self.enabled:
            self._last_trace["trained_router_fallback"] = "disabled"
            return None
        model = self._load_model()
        if not model:
            self._last_trace["trained_router_fallback"] = "no_model"
            return None

        normalized = normalize_text(text)
        query_tokens = set(tokenize(normalized))
        query_grams = set(_char_grams(normalized))
        scored: list[tuple[float, dict[str, Any]]] = []
        for example in model.get("examples", []):
            if not isinstance(example, dict):
                continue
            example_tokens = set(str(item) for item in example.get("tokens", []))
            example_grams = set(str(item) for item in example.get("grams", []))
            token_score = 0.50 * _overlap(query_tokens, example_tokens) + 0.20 * _jaccard(query_tokens, example_tokens)
            gram_score = 0.30 * _dice(query_grams, example_grams)
            containment_bonus = 0.0
            example_normalized = str(example.get("normalized_query", ""))
            if normalized and example_normalized and (normalized in example_normalized or example_normalized in normalized):
                containment_bonus = 0.12
            score = min(1.0, token_score + gram_score + containment_bonus)
            if math.isfinite(score) and score > 0:
                scored.append((score, example))

        if not scored:
            self._last_trace["trained_router_fallback"] = "no_similarity"
            return None

        scored.sort(key=lambda item: item[0], reverse=True)
        top_score = scored[0][0]
        matched = [(score, example) for score, example in scored[:5] if score >= max(self.min_confidence * 0.75, top_score * 0.74)]
        if top_score < self.min_confidence:
            self._last_trace = {
                "trained_router_used": False,
                "trained_router_fallback": "low_confidence",
                "trained_router_confidence": round(top_score, 4),
                "trained_router_min_confidence": self.min_confidence,
                "trained_router_matches": [
                    {"id": str(example.get("id", "")), "score": round(score, 4)}
                    for score, example in scored[:3]
                ],
            }
            return None

        action_scores: dict[str, float] = {}
        plugin_scores: dict[str, float] = {}
        flag_scores: dict[str, float] = {}
        style_scores: dict[str, float] = {}
        for score, example in matched:
            action = str(example.get("expected_action") or "direct_answer")
            action_scores[action] = action_scores.get(action, 0.0) + score
            for plugin_id in example.get("expected_plugins", []):
                plugin = str(plugin_id)
                if enabled_plugins is not None and plugin not in enabled_plugins:
                    continue
                plugin_scores[plugin] = plugin_scores.get(plugin, 0.0) + score
            for flag in example.get("expected_flags", []):
                normalized_flag = str(flag)
                flag_scores[normalized_flag] = flag_scores.get(normalized_flag, 0.0) + score
            for tag in example.get("style_tags", []):
                normalized_tag = str(tag)
                style_scores[normalized_tag] = style_scores.get(normalized_tag, 0.0) + score

        action, action_margin = _weighted_choice(action_scores, "direct_answer")
        if action not in {"direct_answer", "gather_evidence", "ask_clarification", "refuse"}:
            action = "direct_answer"
        plugin_minimum = max(self.min_confidence * 0.8, top_score * 0.55)
        needed_plugins = _unique_weighted(plugin_scores, minimum=plugin_minimum)
        if action == "gather_evidence" and not needed_plugins:
            self._last_trace = {
                "trained_router_used": False,
                "trained_router_fallback": "no_enabled_plugin",
                "trained_router_confidence": round(top_score, 4),
            }
            return None

        confidence = max(0.0, min(0.99, (top_score * 0.78) + (action_margin * 0.22)))
        prediction = RouterPrediction(
            action=action,  # type: ignore[arg-type]
            needed_plugins=needed_plugins,
            confidence=round(confidence, 4),
            flags=_unique_weighted(flag_scores, minimum=max(self.min_confidence * 0.7, top_score * 0.5)),
            style_tags=_unique_weighted(style_scores, minimum=max(self.min_confidence * 0.7, top_score * 0.5)),
            matched_examples=[
                {
                    "id": str(example.get("id", "")),
                    "query": str(example.get("query", "")),
                    "score": round(score, 4),
                }
                for score, example in matched[:3]
            ],
            model_version=int(model.get("version", 0)),
            trained_at=str(model.get("trained_at", "")),
        )
        self._last_trace = {
            "trained_router_used": True,
            "trained_router_confidence": prediction.confidence,
            "trained_router_flags": list(prediction.flags),
            "trained_router_style_tags": list(prediction.style_tags),
            "trained_router_matches": list(prediction.matched_examples),
            "trained_router_model_version": prediction.model_version,
            "trained_router_trained_at": prediction.trained_at,
        }
        return prediction
