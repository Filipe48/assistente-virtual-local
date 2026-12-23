from __future__ import annotations

import array
import hashlib
import math
import struct
import threading
from pathlib import Path
from typing import Any, Sequence


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Computes cosine similarity between two float vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b):
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def serialize_embedding(embedding: Sequence[float]) -> bytes:
    """Serializes a float vector into compact binary format (IEEE 754 float32)."""
    return struct.pack(f"<{len(embedding)}f", *embedding)


def deserialize_embedding(blob: bytes) -> list[float]:
    """Deserializes binary float32 blob back into a list of floats."""
    if not blob:
        return []
    count = len(blob) // 4
    return list(struct.unpack(f"<{count}f", blob))


class FallbackEmbeddingEngine:
    """Deterministic hash-based dense embedding fallback when GGUF model is not present."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        cleaned = (text or "").lower().strip()
        if not cleaned:
            return [0.0] * self.dim

        vec = [0.0] * self.dim
        words = cleaned.split()
        tokens = list(words)
        for word in words:
            if len(word) >= 3:
                for i in range(len(word) - 2):
                    tokens.append(word[i : i + 3])

        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], byteorder="little") % self.dim
            sign = 1.0 if (digest[2] % 2 == 0) else -1.0
            weight = 1.0 + (digest[3] / 255.0)
            vec[idx] += sign * weight

        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 0:
            vec = [x / norm for x in vec]
        return vec


class LocalEmbeddingModel:
    """Thread-safe local embedding model using llama-cpp-python GGUF or fallback."""

    def __init__(
        self,
        model_path: Path | str | None = None,
        *,
        n_threads: int = 4,
        dim: int = 384,
        use_fallback_if_missing: bool = True,
    ) -> None:
        self.model_path = Path(model_path) if model_path else None
        self.n_threads = max(1, int(n_threads))
        self.dim = dim
        self.use_fallback_if_missing = use_fallback_if_missing
        self._llama: Any = None
        self._lock = threading.Lock()
        self._fallback_engine = FallbackEmbeddingEngine(dim=dim)
        self._is_fallback = False
        self._initialized = False

    @property
    def model_name(self) -> str:
        if self.model_path and self.model_path.exists() and not self._is_fallback:
            return self.model_path.stem
        return f"fallback-hash-{self.dim}"

    def _ensure_loaded(self) -> None:
        if self._initialized:
            return

        with self._lock:
            if self._initialized:
                return

            if self.model_path and self.model_path.exists():
                try:
                    import llama_cpp  # type: ignore[import-not-found]

                    self._llama = llama_cpp.Llama(
                        model_path=str(self.model_path),
                        embedding=True,
                        n_threads=self.n_threads,
                        verbose=False,
                    )
                    self._is_fallback = False
                    self._initialized = True
                    return
                except Exception:
                    if not self.use_fallback_if_missing:
                        raise
                    self._is_fallback = True
                    self._initialized = True
                    return

            if not self.use_fallback_if_missing:
                raise FileNotFoundError(f"Embedding model file not found at: {self.model_path}")

            self._is_fallback = True
            self._initialized = True

    def embed_text(self, text: str) -> list[float]:
        """Generate normalized embedding vector for a single string."""
        self._ensure_loaded()

        cleaned = (text or "").strip()
        if not cleaned:
            return [0.0] * self.dim

        if self._is_fallback or self._llama is None:
            return self._fallback_engine.embed(cleaned)

        with self._lock:
            try:
                res = self._llama.create_embedding(cleaned)
                raw = res["data"][0]["embedding"]
                norm = math.sqrt(sum(x * x for x in raw))
                if norm > 0:
                    return [x / norm for x in raw]
                return raw
            except Exception:
                if self.use_fallback_if_missing:
                    return self._fallback_engine.embed(cleaned)
                raise

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate normalized embedding vectors for multiple strings."""
        return [self.embed_text(t) for t in texts]

    def similarity(self, text_a: str, text_b: str) -> float:
        """Compute cosine similarity between two texts."""
        emb_a = self.embed_text(text_a)
        emb_b = self.embed_text(text_b)
        return cosine_similarity(emb_a, emb_b)
