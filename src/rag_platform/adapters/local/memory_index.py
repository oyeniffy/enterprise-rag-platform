"""In-memory hybrid index for tests and the mock profile.

Scores blend cosine similarity with lexical overlap. Real ranking quality comes from the
production index; this adapter exists to enforce the contract, in particular the mandatory
tenant and principal filters.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from rag_platform.adapters.local.hash_embedder import tokenize
from rag_platform.domain.retrieval import IndexedChunk, SearchCandidate, SearchRequest
from rag_platform.ports.errors import EmbeddingMismatchError

_VECTOR_WEIGHT = 0.7
_LEXICAL_WEIGHT = 0.3


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return 0.0 if norm == 0.0 else dot / norm


class InMemoryVectorIndex:
    def __init__(self, *, dimension: int, fingerprint: str) -> None:
        self._dimension = dimension
        self._fingerprint = fingerprint
        self._items: dict[tuple[str, str], IndexedChunk] = {}

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    async def upsert(self, chunks: Sequence[IndexedChunk]) -> None:
        for item in chunks:
            if len(item.vector) != self._dimension:
                raise EmbeddingMismatchError("vector dimension does not match the index")
            if item.embedding_fingerprint != self._fingerprint:
                raise EmbeddingMismatchError("embedding fingerprint does not match the index")
        for item in chunks:
            self._items[(item.chunk.tenant_id, item.chunk.chunk_id)] = item

    async def search(self, request: SearchRequest) -> list[SearchCandidate]:
        if len(request.query_vector) != self._dimension:
            raise EmbeddingMismatchError("query vector dimension does not match the index")
        query_tokens = set(tokenize(request.query_text))
        scored: list[tuple[float, IndexedChunk]] = []
        for (tenant_id, _), item in self._items.items():
            if tenant_id != request.tenant_id:
                continue
            if not item.chunk.principals & request.principals:
                continue
            chunk_tokens = set(tokenize(item.chunk.text))
            lexical = len(query_tokens & chunk_tokens) / len(query_tokens) if query_tokens else 0.0
            score = _VECTOR_WEIGHT * _cosine(request.query_vector, item.vector)
            score += _LEXICAL_WEIGHT * lexical
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], pair[1].chunk.chunk_id))
        return [
            SearchCandidate(
                chunk_id=item.chunk.chunk_id,
                document_id=item.chunk.document_id,
                version_id=item.chunk.version_id,
                score=score,
                text=item.chunk.text,
                source_location=item.chunk.source_location,
            )
            for score, item in scored[: request.top_k]
        ]

    async def count_version(self, tenant_id: str, version_id: str) -> int:
        return sum(
            1
            for key, item in self._items.items()
            if key[0] == tenant_id and item.chunk.version_id == version_id
        )

    async def delete_version(self, tenant_id: str, version_id: str) -> int:
        doomed = [
            key
            for key, item in self._items.items()
            if key[0] == tenant_id and item.chunk.version_id == version_id
        ]
        for key in doomed:
            del self._items[key]
        return len(doomed)
