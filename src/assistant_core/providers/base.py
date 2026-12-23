from __future__ import annotations

from abc import ABC, abstractmethod

from collections.abc import AsyncIterator

from assistant_core.types import ProviderResult


class LLMProvider(ABC):
    @abstractmethod
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        raise NotImplementedError

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        result = await self.generate(messages, max_tokens=max_tokens)
        if result.text:
            yield result.text

    @abstractmethod
    async def classify(self, text: str) -> str:
        raise NotImplementedError

    @abstractmethod
    async def ensure_loaded(self) -> tuple[bool, str]:
        raise NotImplementedError

    @abstractmethod
    async def unload(self) -> tuple[bool, str]:
        raise NotImplementedError

    @abstractmethod
    def status(self) -> dict[str, object]:
        raise NotImplementedError

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        return max(1, int(len(text) / 3.5) + 1)

    def count_messages_tokens(self, messages: list[dict[str, str]]) -> int:
        total = 3
        for msg in messages:
            role = str(msg.get("role", ""))
            content = str(msg.get("content", ""))
            total += 4 + self.count_tokens(role) + self.count_tokens(content)
        return total
