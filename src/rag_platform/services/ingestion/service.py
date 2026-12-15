"""Submitting, inspecting and deleting documents. The worker does the heavy lifting."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from rag_platform.domain.documents import Document, DocumentVersion, VersionState
from rag_platform.domain.identity import Principal
from rag_platform.ports.blob_store import BlobStore
from rag_platform.ports.embedder import Embedder
from rag_platform.ports.errors import ConflictError, NotFoundError, UnsupportedMediaError
from rag_platform.ports.job_queue import JobQueue
from rag_platform.ports.metadata_store import MetadataStore
from rag_platform.ports.parser import DocumentParser
from rag_platform.services.ingestion.chunker import ChunkerConfig
from rag_platform.services.ingestion.policy import (
    acl_revision,
    require_knowledge_owner,
    resolve_acl,
)
from rag_platform.services.ingestion.validation import IngestionLimits, validate_upload

INGEST_JOB = "ingest_version"
PURGE_JOB = "purge_document"
_MAX_GENERATIONS = 100


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Submission:
    document_id: str
    version_id: str
    state: VersionState
    unchanged: bool


class IngestionService:
    def __init__(
        self,
        *,
        blobs: BlobStore,
        metadata: MetadataStore,
        queue: JobQueue,
        parsers: Sequence[DocumentParser],
        embedder: Embedder,
        chunker: ChunkerConfig,
        limits: IngestionLimits,
    ) -> None:
        self._blobs = blobs
        self._metadata = metadata
        self._queue = queue
        self._parsers = tuple(parsers)
        self._embedder = embedder
        self._chunker = chunker
        self._limits = limits

    def _parser_for(self, mime_type: str) -> DocumentParser:
        for parser in self._parsers:
            if parser.supports(mime_type):
                return parser
        raise UnsupportedMediaError("unsupported media type")

    def fingerprint(self, mime_type: str) -> str:
        """Everything that, if changed, must produce a new version of the same content."""
        parser = self._parser_for(mime_type).info().fingerprint
        return "|".join([parser, self._chunker.fingerprint(), self._embedder.info().fingerprint])

    async def _find_version(self, tenant_id: str, version_id: str) -> DocumentVersion | None:
        try:
            return await self._metadata.get_version(tenant_id, version_id)
        except NotFoundError:
            return None

    async def submit(
        self,
        principal: Principal,
        *,
        source_id: str,
        external_key: str,
        mime_type: str,
        data: bytes,
        acl: Collection[str] | None = None,
    ) -> Submission:
        require_knowledge_owner(principal)
        validate_upload(data, mime_type, self._limits)
        grants = resolve_acl(principal, acl)
        fingerprint = self.fingerprint(mime_type)
        tenant = principal.tenant_id
        blob = await self._blobs.put(tenant, data)
        document_id = _digest("doc", tenant, source_id, external_key)
        revision = acl_revision(grants)

        version_id, existing = "", None
        for generation in range(_MAX_GENERATIONS):
            version_id = _digest(
                "ver", document_id, blob.sha256, revision, fingerprint, str(generation)
            )
            existing = await self._find_version(tenant, version_id)
            if existing is None or existing.state is not VersionState.TOMBSTONED:
                break
        else:
            raise ConflictError("too many deleted generations of this document")

        if existing is not None and existing.state is VersionState.PUBLISHED:
            return Submission(document_id, version_id, existing.state, unchanged=True)

        await self._metadata.upsert_document(
            Document(
                document_id=document_id,
                tenant_id=tenant,
                source_id=source_id,
                external_key=external_key,
            )
        )
        version = await self._metadata.put_version(
            DocumentVersion(
                version_id=version_id,
                document_id=document_id,
                tenant_id=tenant,
                source_sha256=blob.sha256,
                acl_revision=revision,
            ),
            grants,
        )
        key = version_id
        if existing is not None and existing.state is VersionState.FAILED:
            version = await self._metadata.transition_version(
                tenant, version_id, VersionState.DISCOVERED
            )
            key = f"{version_id}:replay:{uuid.uuid4().hex[:8]}"
        await self._queue.enqueue(
            INGEST_JOB,
            {
                "tenant_id": tenant,
                "document_id": document_id,
                "version_id": version_id,
                "sha256": blob.sha256,
                "size": str(blob.size),
                "mime_type": mime_type,
            },
            key,
        )
        return Submission(document_id, version_id, version.state, unchanged=False)

    async def get_document(self, principal: Principal, document_id: str) -> Document:
        require_knowledge_owner(principal)
        return await self._metadata.get_document(principal.tenant_id, document_id)

    async def get_version(
        self, principal: Principal, document_id: str, version_id: str
    ) -> DocumentVersion:
        require_knowledge_owner(principal)
        version = await self._metadata.get_version(principal.tenant_id, version_id)
        if version.document_id != document_id:
            raise NotFoundError("version not found")
        return version

    async def delete(self, principal: Principal, document_id: str) -> None:
        """Access ends immediately; index entries are purged by a follow-up job."""
        require_knowledge_owner(principal)
        tenant = principal.tenant_id
        versions = await self._metadata.list_versions(tenant, document_id)
        await self._metadata.tombstone_document(tenant, document_id)
        ids = sorted(version.version_id for version in versions)
        await self._queue.enqueue(
            PURGE_JOB,
            {"tenant_id": tenant, "document_id": document_id, "version_ids": ",".join(ids)},
            f"purge:{_digest(document_id, *ids)}",
        )
