"""Deterministic hashing embedder for tests and the local profile.

It proves pipeline wiring and gives stable lexical similarity. It is not a semantic model.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

from rag_platform.ports.embedder import EmbedderInfo

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class HashEmbedder:
    def __init__(self, dimension: int = 256) -> None:
        if dimension < 8:
            raise ValueError("dimension must be at least 8")
        self._dimension = dimension

    def info(self) -> EmbedderInfo:
        return EmbedderInfo(
            provider="local",
            model="hash-embedder",
            dimension=self._dimension,
            fingerprint=f"local:hash-embedder:v1:{self._dimension}",
        )

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for token in tokenize(text):
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimension
            vector[index] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            return vector
        return [value / norm for value in vector]
