from __future__ import annotations

import asyncio
import inspect
import os
import re
import threading
from pathlib import Path
from typing import Any, cast

from llama_cpp import Llama

from assistant_core.providers.base import LLMProvider
from assistant_core.settings import AppSettings
from assistant_core.types import ProviderResult


class LlamaCppProvider(LLMProvider):
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._llm: Llama | None = None
        self._error = ""
        self._lock = threading.Lock()
        self._generate_lock = asyncio.Semaphore(1)
        self._model_name = settings.model_path.name
        self._llama_kwargs = self._build_kwargs(settings)

    def _build_kwargs(self, settings: AppSettings) -> dict[str, Any]:
        params = inspect.signature(Llama.__init__).parameters
        kwargs: dict[str, Any] = {
            "model_path": str(settings.model_path),
            "n_ctx": settings.n_ctx,
            "n_threads": settings.n_threads,
            "n_gpu_layers": settings.n_gpu_layers,
            "verbose": False,
        }
        if "n_threads_batch" in params:
            kwargs["n_threads_batch"] = settings.n_threads
        if "use_mmap" in params:
            kwargs["use_mmap"] = True
        return kwargs

    async def ensure_loaded(self) -> tuple[bool, str]:
        return await asyncio.to_thread(self._ensure_loaded_sync)

    def _ensure_loaded_sync(self) -> tuple[bool, str]:
        with self._lock:
            if self._llm is not None:
                return True, "Modelo ja carregado."
            if not self.settings.model_path.exists():
                self._error = f"Modelo nao encontrado em {self.settings.model_path}"
                return False, self._error
            try:
                self._llm = Llama(**self._llama_kwargs)
                self._error = ""
                return True, f"Modelo carregado: {self._model_name}"
            except Exception as exc:
                self._llm = None
                self._error = str(exc)
                return False, self._error

    async def unload(self) -> tuple[bool, str]:
        return await asyncio.to_thread(self._unload_sync)

    def _unload_sync(self) -> tuple[bool, str]:
        with self._lock:
            if self._llm is None:
                return True, "Modelo ja desligado."
            try:
                if hasattr(self._llm, "close"):
                    self._llm.close()
            except Exception as exc:
                self._error = str(exc)
                return False, self._error
            self._llm = None
            self._error = ""
            return True, "Modelo desligado."

    def status(self) -> dict[str, object]:
        return {
            "loaded": self._llm is not None,
            "model_name": self._model_name,
            "model_path": str(self.settings.model_path),
            "error": self._error,
            "n_ctx": self.settings.n_ctx,
            "max_tokens": self.settings.max_tokens,
            "n_threads": self.settings.n_threads,
            "n_gpu_layers": self.settings.n_gpu_layers,
            "temperature": self.settings.temperature,
        }

    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        async with self._generate_lock:
            ok, message = await self.ensure_loaded()
            if not ok:
                raise RuntimeError(message)
            return await asyncio.to_thread(self._generate_sync, messages, max_tokens or self.settings.max_tokens)

    def _generate_sync(self, messages: list[dict[str, str]], max_tokens: int) -> ProviderResult:
        assert self._llm is not None
        response = cast(Any, self._llm.create_chat_completion)(
            messages=cast(Any, self._prepare_messages(messages)),
            max_tokens=max_tokens,
            temperature=self.settings.temperature,
            stream=False,
        )
        choices = response.get("choices", []) if isinstance(response, dict) else []
        choice = choices[0] if choices and isinstance(choices[0], dict) else {}
        message = choice.get("message", {})
        content = str(message.get("content") or "").strip() if isinstance(message, dict) else ""
        content = self._strip_reasoning(content)
        return ProviderResult(text=content, model_name=self._model_name, finish_reason=str(choice.get("finish_reason", "stop")))

    def _prepare_messages(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        prepared = [dict(message) for message in messages]
        if not self._model_name.lower().startswith("qwen3"):
            return prepared
        for message in reversed(prepared):
            if message.get("role") != "user":
                continue
            content = str(message.get("content") or "")
            if "/no_think" not in content and "/think" not in content:
                message["content"] = f"{content.rstrip()} /no_think"
            break
        return prepared

    def _strip_reasoning(self, content: str) -> str:
        cleaned = re.sub(r"(?is)<think>.*?</think>\s*", "", content).strip()
        if "<think>" in cleaned.lower():
            cleaned = re.sub(r"(?is)<think>.*", "", cleaned).strip()
        return cleaned

    async def classify(self, text: str) -> str:
        prompt = (
            "Classifique o pedido do usuario em apenas uma palavra dentre: "
            "direct_answer, gather_evidence, ask_clarification.\n"
            f"Pedido: {text}"
        )
        result = await self.generate(
            [
                {"role": "system", "content": "Responda apenas com o rotulo pedido."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=16,
        )
        label = result.text.lower().split()[0].strip(" .,:;")
        if label not in {"direct_answer", "gather_evidence", "ask_clarification"}:
            return "direct_answer"
        return label
