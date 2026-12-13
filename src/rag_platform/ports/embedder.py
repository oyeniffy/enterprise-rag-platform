"""Embedding port."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class EmbedderInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    dimension: int = Field(gt=0)
    fingerprint: str = Field(min_length=1)


class Embedder(Protocol):
    def info(self) -> EmbedderInfo: ...

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per text, each of length `info().dimension`."""
        ...
