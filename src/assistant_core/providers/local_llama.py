from __future__ import annotations

import asyncio
import inspect
import os
import re
import threading
from collections.abc import AsyncIterator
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

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        async with self._generate_lock:
            ok, message = await self.ensure_loaded()
            if not ok:
                raise RuntimeError(message)
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[Any] = asyncio.Queue()
            stop_event = threading.Event()
            target_tokens = max_tokens or self.settings.max_tokens

            worker_thread = threading.Thread(
                target=self._generate_stream_sync,
                args=(messages, target_tokens, queue, stop_event, loop),
                daemon=True,
            )
            worker_thread.start()

            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    if isinstance(item, Exception):
                        raise item
                    yield item
            finally:
                stop_event.set()

    def _generate_stream_sync(
        self,
        messages: list[dict[str, str]],
        max_tokens: int,
        queue: asyncio.Queue[Any],
        stop_event: threading.Event,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        try:
            assert self._llm is not None
            response_stream = cast(Any, self._llm.create_chat_completion)(
                messages=cast(Any, self._prepare_messages(messages)),
                max_tokens=max_tokens,
                temperature=self.settings.temperature,
                stream=True,
            )
            in_think = False
            buffer = ""
            for chunk in response_stream:
                if stop_event.is_set():
                    break
                choices = chunk.get("choices", []) if isinstance(chunk, dict) else []
                if not choices:
                    continue
                choice = choices[0] if isinstance(choices[0], dict) else {}
                delta = choice.get("delta", {}) if isinstance(choice, dict) else {}
                text = str(delta.get("content") or "")
                if not text:
                    continue

                buffer += text
                while buffer:
                    if in_think:
                        if "</think>" in buffer.lower():
                            idx = buffer.lower().find("</think>")
                            buffer = buffer[idx + 8 :].lstrip()
                            in_think = False
                        else:
                            buffer = ""
                            break
                    else:
                        if "<think>" in buffer.lower():
                            idx = buffer.lower().find("<think>")
                            before = buffer[:idx]
                            if before:
                                loop.call_soon_threadsafe(queue.put_nowait, before)
                            buffer = buffer[idx + 7 :]
                            in_think = True
                        elif any(buffer.endswith(tag_prefix) for tag_prefix in ("<", "<t", "<th", "<thi", "<thin", "<think")):
                            break
                        else:
                            loop.call_soon_threadsafe(queue.put_nowait, buffer)
                            buffer = ""
            if buffer and not in_think:
                if not buffer.strip().startswith("<think>"):
                    loop.call_soon_threadsafe(queue.put_nowait, buffer)
            loop.call_soon_threadsafe(queue.put_nowait, None)
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, exc)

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
        max_prompt_chars = 1500
        safe_text = text if len(text) <= max_prompt_chars else text[:max_prompt_chars] + "..."
        prompt = (
            "Classifique o pedido do usuario em apenas uma palavra dentre: "
            "direct_answer, gather_evidence, ask_clarification.\n"
            f"Pedido: {safe_text}"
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

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        with self._lock:
            if self._llm is not None:
                try:
                    return len(self._llm.tokenize(text.encode("utf-8"), add_bos=False, special=True))
                except Exception:
                    pass
        return max(1, int(len(text) / 3.5) + 1)

    def count_messages_tokens(self, messages: list[dict[str, str]]) -> int:
        prepared = self._prepare_messages(messages)
        with self._lock:
            if self._llm is not None:
                try:
                    total = 3
                    for msg in prepared:
                        role = str(msg.get("role", ""))
                        content = str(msg.get("content", ""))
                        role_tokens = len(self._llm.tokenize(role.encode("utf-8"), add_bos=False, special=True))
                        content_tokens = len(self._llm.tokenize(content.encode("utf-8"), add_bos=False, special=True))
                        total += 4 + role_tokens + content_tokens
                    return total
                except Exception:
                    pass
        return super().count_messages_tokens(prepared)
