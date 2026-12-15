"""Relational metadata port: a tenant-scoped repository for documents, versions and ACLs."""

from __future__ import annotations

from collections.abc import Collection
from typing import Protocol

from rag_platform.domain.documents import Document, DocumentVersion, VersionState


class MetadataStore(Protocol):
    async def upsert_document(self, document: Document) -> Document:
        """Create or update identity fields. `active_version_id` is managed only by
        `publish_version`."""
        ...

    async def get_document(self, tenant_id: str, document_id: str) -> Document:
        """Raises NotFoundError for unknown ids and for other tenants' ids."""
        ...

    async def put_version(self, version: DocumentVersion, acl: frozenset[str]) -> DocumentVersion:
        """Idempotent for identical content; raises ConflictError if the same version id
        arrives with different content (versions are immutable)."""
        ...

    async def get_version(self, tenant_id: str, version_id: str) -> DocumentVersion: ...

    async def get_acl(self, tenant_id: str, version_id: str) -> frozenset[str]: ...

    async def list_versions(self, tenant_id: str, document_id: str) -> list[DocumentVersion]:
        """Every version of a document, oldest first. Raises NotFoundError for unknown ids."""
        ...

    async def transition_version(
        self,
        tenant_id: str,
        version_id: str,
        new_state: VersionState,
        *,
        failure_reason: str | None = None,
    ) -> DocumentVersion:
        """Enforces the state machine; raises ConflictError for illegal moves.
        Publishing goes through `publish_version`. `failure_reason` (an error class, never
        content) is recorded when moving to `failed` and cleared when a replay starts."""
        ...

    async def publish_version(self, tenant_id: str, document_id: str, version_id: str) -> None:
        """Atomically make an `indexed` version the active one and mark the previous
        published version `superseded`. Idempotent."""
        ...

    async def tombstone_document(self, tenant_id: str, document_id: str) -> None:
        """Tombstone the document and every version. Idempotent."""
        ...

    async def authorize_versions(
        self, tenant_id: str, principals: frozenset[str], version_ids: Collection[str]
    ) -> frozenset[str]:
        """The authoritative access recheck. Returns only versions that are the document's
        active published version and whose ACL intersects `principals`."""
        ...
