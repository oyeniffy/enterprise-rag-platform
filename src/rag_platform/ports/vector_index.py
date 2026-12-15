"""Vector and keyword index port."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from rag_platform.domain.retrieval import IndexedChunk, SearchCandidate, SearchRequest


class VectorIndex(Protocol):
    @property
    def dimension(self) -> int:
        """Vector length this index accepts."""
        ...

    @property
    def fingerprint(self) -> str:
        """Embedding fingerprint this index was built for."""
        ...

    async def upsert(self, chunks: Sequence[IndexedChunk]) -> None:
        """Idempotent by chunk id. Raises EmbeddingMismatchError on a wrong dimension or
        embedding fingerprint."""
        ...

    async def search(self, request: SearchRequest) -> list[SearchCandidate]:
        """Never returns a chunk outside the request's tenant or principal set.
        Results are ordered by descending score and limited to `top_k`."""
        ...

    async def count_version(self, tenant_id: str, version_id: str) -> int:
        """How many chunks of the version are currently indexed (used to verify ingestion)."""
        ...

    async def delete_version(self, tenant_id: str, version_id: str) -> int:
        """Remove every chunk of a version. Idempotent; returns how many were removed."""
        ...
