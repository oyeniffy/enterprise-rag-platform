"""Documents, versions and chunks, including the version state machine."""

from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from rag_platform.domain.identity import TENANT_ID_PATTERN

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class VersionState(StrEnum):
    """Lifecycle of one document version. `published` is the only query-visible state."""

    DISCOVERED = "discovered"
    PARSED = "parsed"
    CHUNKED = "chunked"
    EMBEDDED = "embedded"
    INDEXED = "indexed"
    PUBLISHED = "published"
    FAILED = "failed"
    SUPERSEDED = "superseded"
    TOMBSTONED = "tombstoned"

    def can_transition_to(self, new_state: VersionState) -> bool:
        return new_state in _ALLOWED_TRANSITIONS[self]


_ALLOWED_TRANSITIONS: dict[VersionState, frozenset[VersionState]] = {
    VersionState.DISCOVERED: frozenset(
        {VersionState.PARSED, VersionState.FAILED, VersionState.TOMBSTONED}
    ),
    VersionState.PARSED: frozenset(
        {VersionState.CHUNKED, VersionState.FAILED, VersionState.TOMBSTONED}
    ),
    VersionState.CHUNKED: frozenset(
        {VersionState.EMBEDDED, VersionState.FAILED, VersionState.TOMBSTONED}
    ),
    VersionState.EMBEDDED: frozenset(
        {VersionState.INDEXED, VersionState.FAILED, VersionState.TOMBSTONED}
    ),
    VersionState.INDEXED: frozenset(
        {VersionState.PUBLISHED, VersionState.FAILED, VersionState.TOMBSTONED}
    ),
    VersionState.PUBLISHED: frozenset({VersionState.SUPERSEDED, VersionState.TOMBSTONED}),
    # An operator can replay a failed version from the start.
    VersionState.FAILED: frozenset({VersionState.DISCOVERED, VersionState.TOMBSTONED}),
    VersionState.SUPERSEDED: frozenset({VersionState.TOMBSTONED}),
    VersionState.TOMBSTONED: frozenset(),
}


class Document(BaseModel):
    model_config = ConfigDict(frozen=True)

    document_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    source_id: str = Field(min_length=1, max_length=128)
    external_key: str = Field(min_length=1, max_length=512)
    active_version_id: str | None = None


class DocumentVersion(BaseModel):
    model_config = ConfigDict(frozen=True)

    version_id: str = Field(min_length=1, max_length=128)
    document_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    source_sha256: str = Field(pattern=SHA256_PATTERN)
    acl_revision: str = Field(min_length=1, max_length=64)
    state: VersionState = VersionState.DISCOVERED
    failure_reason: str | None = Field(default=None, max_length=200)


def make_chunk_id(document_id: str, version_id: str, ordinal: int) -> str:
    """Deterministic chunk id so re-ingesting the same version never duplicates chunks."""
    material = f"{document_id}||{version_id}||{ordinal}".encode()
    return hashlib.sha256(material).hexdigest()


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str = Field(pattern=SHA256_PATTERN)
    document_id: str = Field(min_length=1, max_length=128)
    version_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    ordinal: int = Field(ge=0)
    text: str = Field(min_length=1)
    content_hash: str = Field(pattern=SHA256_PATTERN)
    principals: frozenset[str] = Field(min_length=1)
    source_location: str = ""

    @classmethod
    def build(
        cls,
        *,
        document_id: str,
        version_id: str,
        tenant_id: str,
        ordinal: int,
        text: str,
        principals: frozenset[str],
        source_location: str = "",
    ) -> Chunk:
        return cls(
            chunk_id=make_chunk_id(document_id, version_id, ordinal),
            document_id=document_id,
            version_id=version_id,
            tenant_id=tenant_id,
            ordinal=ordinal,
            text=text,
            content_hash=hashlib.sha256(text.encode()).hexdigest(),
            principals=principals,
            source_location=source_location,
        )
