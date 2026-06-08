from __future__ import annotations

from abc import ABC, abstractmethod

from assistant_core.types import ProviderResult


class LLMProvider(ABC):
    @abstractmethod
    async def generate(self, messages: list[dict[str, str]], *, max_tokens: int | None = None) -> ProviderResult:
        raise NotImplementedError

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
