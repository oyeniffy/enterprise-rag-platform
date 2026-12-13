"""Shared builders for tests."""

from __future__ import annotations

from rag_platform.adapters.local.hash_embedder import HashEmbedder
from rag_platform.domain.documents import Chunk, Document, DocumentVersion
from rag_platform.domain.retrieval import IndexedChunk, SearchRequest

TENANT_A = "tenant-a"
TENANT_B = "tenant-b"
STAFF = frozenset({"g:staff"})
SHA_A = "a" * 64
SHA_B = "b" * 64


def make_chunk(
    text: str,
    *,
    tenant: str = TENANT_A,
    principals: frozenset[str] = STAFF,
    ordinal: int = 0,
    version: str = "v1",
    document: str = "doc-1",
) -> Chunk:
    return Chunk.build(
        document_id=document,
        version_id=version,
        tenant_id=tenant,
        ordinal=ordinal,
        text=text,
        principals=principals,
        source_location=f"{document}#{ordinal}",
    )


async def embed(text: str, dimension: int = 64) -> list[float]:
    return (await HashEmbedder(dimension).embed([text]))[0]


async def indexed(chunk: Chunk, *, dimension: int = 64, fingerprint: str = "fp-1") -> IndexedChunk:
    return IndexedChunk(
        chunk=chunk,
        vector=await embed(chunk.text, dimension),
        embedding_fingerprint=fingerprint,
    )


async def search_request(
    text: str,
    *,
    tenant: str = TENANT_A,
    principals: frozenset[str] = STAFF,
    top_k: int = 10,
    dimension: int = 64,
) -> SearchRequest:
    return SearchRequest(
        tenant_id=tenant,
        principals=principals,
        query_text=text,
        query_vector=await embed(text, dimension),
        top_k=top_k,
    )


def make_document(tenant: str = TENANT_A, document_id: str = "doc-1") -> Document:
    return Document(
        document_id=document_id, tenant_id=tenant, source_id="source-1", external_key="key-1"
    )


def make_version(
    version_id: str = "v1",
    *,
    tenant: str = TENANT_A,
    document_id: str = "doc-1",
    sha: str = SHA_A,
    acl_revision: str = "r1",
) -> DocumentVersion:
    return DocumentVersion(
        version_id=version_id,
        document_id=document_id,
        tenant_id=tenant,
        source_sha256=sha,
        acl_revision=acl_revision,
    )
