"""Safe retrieval: filter inside the index, then recheck against the source of truth."""

from __future__ import annotations

from rag_platform.domain.identity import Principal
from rag_platform.domain.retrieval import SearchCandidate, SearchRequest
from rag_platform.ports.embedder import Embedder
from rag_platform.ports.metadata_store import MetadataStore
from rag_platform.ports.vector_index import VectorIndex


class RetrievalService:
    def __init__(
        self,
        *,
        embedder: Embedder,
        index: VectorIndex,
        metadata: MetadataStore,
        candidate_pool: int = 50,
    ) -> None:
        self._embedder = embedder
        self._index = index
        self._metadata = metadata
        self._candidate_pool = candidate_pool

    async def retrieve(
        self, principal: Principal, query: str, top_k: int = 8
    ) -> list[SearchCandidate]:
        """Candidates come from the index already filtered by tenant and principals. Each is
        then rechecked: only the active published version of a document the caller may see
        survives, so stale or revoked index entries can never reach an answer."""
        (vector,) = await self._embedder.embed([query])
        candidates = await self._index.search(
            SearchRequest(
                tenant_id=principal.tenant_id,
                principals=principal.principal_ids,
                query_text=query,
                query_vector=vector,
                top_k=self._candidate_pool,
            )
        )
        allowed = await self._metadata.authorize_versions(
            principal.tenant_id,
            principal.principal_ids,
            {candidate.version_id for candidate in candidates},
        )
        return [candidate for candidate in candidates if candidate.version_id in allowed][:top_k]
