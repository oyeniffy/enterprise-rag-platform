"""In-memory metadata store implementing the tenant-scoped repository contract."""

from __future__ import annotations

import asyncio
from collections.abc import Collection

from rag_platform.domain.documents import Document, DocumentVersion, VersionState
from rag_platform.ports.errors import ConflictError, InvalidRequestError, NotFoundError

_Key = tuple[str, str]


class InMemoryMetadataStore:
    def __init__(self) -> None:
        self._documents: dict[_Key, Document] = {}
        self._versions: dict[_Key, DocumentVersion] = {}
        self._acls: dict[_Key, frozenset[str]] = {}
        self._lock = asyncio.Lock()

    async def upsert_document(self, document: Document) -> Document:
        async with self._lock:
            key = (document.tenant_id, document.document_id)
            existing = self._documents.get(key)
            active = existing.active_version_id if existing else None
            stored = document.model_copy(update={"active_version_id": active})
            self._documents[key] = stored
            return stored

    async def get_document(self, tenant_id: str, document_id: str) -> Document:
        try:
            return self._documents[(tenant_id, document_id)]
        except KeyError:
            raise NotFoundError("document not found") from None

    async def put_version(self, version: DocumentVersion, acl: frozenset[str]) -> DocumentVersion:
        if not acl:
            raise InvalidRequestError("a version needs a non-empty ACL")
        if version.state is not VersionState.DISCOVERED:
            raise InvalidRequestError("new versions start in the discovered state")
        async with self._lock:
            if (version.tenant_id, version.document_id) not in self._documents:
                raise NotFoundError("document not found")
            key = (version.tenant_id, version.version_id)
            existing = self._versions.get(key)
            if existing is None:
                self._versions[key] = version
                self._acls[key] = acl
                return version
            same = (
                existing.document_id == version.document_id
                and existing.source_sha256 == version.source_sha256
                and existing.acl_revision == version.acl_revision
                and self._acls[key] == acl
            )
            if not same:
                raise ConflictError("versions are immutable")
            return existing

    async def get_version(self, tenant_id: str, version_id: str) -> DocumentVersion:
        try:
            return self._versions[(tenant_id, version_id)]
        except KeyError:
            raise NotFoundError("version not found") from None

    async def get_acl(self, tenant_id: str, version_id: str) -> frozenset[str]:
        try:
            return self._acls[(tenant_id, version_id)]
        except KeyError:
            raise NotFoundError("version not found") from None

    async def list_versions(self, tenant_id: str, document_id: str) -> list[DocumentVersion]:
        await self.get_document(tenant_id, document_id)
        return [
            version
            for key, version in self._versions.items()
            if key[0] == tenant_id and version.document_id == document_id
        ]

    async def transition_version(
        self,
        tenant_id: str,
        version_id: str,
        new_state: VersionState,
        *,
        failure_reason: str | None = None,
    ) -> DocumentVersion:
        async with self._lock:
            version = await self.get_version(tenant_id, version_id)
            if version.state is new_state:
                return version
            if new_state is VersionState.PUBLISHED:
                raise ConflictError("publish through publish_version")
            if new_state is VersionState.SUPERSEDED:
                raise ConflictError("superseded is set by publish_version")
            if not version.state.can_transition_to(new_state):
                raise ConflictError(f"illegal transition {version.state} -> {new_state}")
            reason = failure_reason or "unknown" if new_state is VersionState.FAILED else None
            updated = version.model_copy(update={"state": new_state, "failure_reason": reason})
            self._versions[(tenant_id, version_id)] = updated
            if new_state is VersionState.TOMBSTONED:
                self._clear_active_pointer(tenant_id, version)
            return updated

    def _clear_active_pointer(self, tenant_id: str, version: DocumentVersion) -> None:
        key = (tenant_id, version.document_id)
        document = self._documents.get(key)
        if document and document.active_version_id == version.version_id:
            self._documents[key] = document.model_copy(update={"active_version_id": None})

    async def publish_version(self, tenant_id: str, document_id: str, version_id: str) -> None:
        async with self._lock:
            document = await self.get_document(tenant_id, document_id)
            version = await self.get_version(tenant_id, version_id)
            if version.document_id != document_id:
                raise NotFoundError("version not found")
            if version.state is VersionState.PUBLISHED and document.active_version_id == version_id:
                return
            if version.state is not VersionState.INDEXED:
                raise ConflictError("only an indexed version can be published")
            previous_id = document.active_version_id
            if previous_id and previous_id != version_id:
                previous = self._versions[(tenant_id, previous_id)]
                if previous.state is VersionState.PUBLISHED:
                    self._versions[(tenant_id, previous_id)] = previous.model_copy(
                        update={"state": VersionState.SUPERSEDED}
                    )
            self._versions[(tenant_id, version_id)] = version.model_copy(
                update={"state": VersionState.PUBLISHED}
            )
            self._documents[(tenant_id, document_id)] = document.model_copy(
                update={"active_version_id": version_id}
            )

    async def tombstone_document(self, tenant_id: str, document_id: str) -> None:
        async with self._lock:
            document = await self.get_document(tenant_id, document_id)
            for key, version in list(self._versions.items()):
                if key[0] == tenant_id and version.document_id == document_id:
                    self._versions[key] = version.model_copy(
                        update={"state": VersionState.TOMBSTONED}
                    )
            self._documents[(tenant_id, document_id)] = document.model_copy(
                update={"active_version_id": None}
            )

    async def authorize_versions(
        self, tenant_id: str, principals: frozenset[str], version_ids: Collection[str]
    ) -> frozenset[str]:
        allowed: set[str] = set()
        for version_id in version_ids:
            version = self._versions.get((tenant_id, version_id))
            if version is None or version.state is not VersionState.PUBLISHED:
                continue
            document = self._documents.get((tenant_id, version.document_id))
            if document is None or document.active_version_id != version_id:
                continue
            if self._acls[(tenant_id, version_id)] & principals:
                allowed.add(version_id)
        return frozenset(allowed)
