"""Retrieval types. Tenant and principal filters are mandatory by construction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from rag_platform.domain.documents import Chunk
from rag_platform.domain.identity import TENANT_ID_PATTERN


class IndexedChunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk: Chunk
    vector: list[float] = Field(min_length=1)
    embedding_fingerprint: str = Field(min_length=1)


class SearchRequest(BaseModel):
    """A search can only be built with a tenant and a non-empty principal set."""

    model_config = ConfigDict(frozen=True)

    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    principals: frozenset[str] = Field(min_length=1)
    query_text: str = Field(min_length=1)
    query_vector: list[float] = Field(min_length=1)
    top_k: int = Field(default=50, ge=1, le=200)


class SearchCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    document_id: str
    version_id: str
    score: float
    text: str
    source_location: str = ""
