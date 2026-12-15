"""Submission rules: who may ingest, what may be ingested, and idempotent identity."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag_platform.domain.documents import VersionState
from rag_platform.ports.errors import (
    AuthorizationError,
    InvalidRequestError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaError,
)
from rag_platform.services.ingestion.validation import IngestionLimits
from tests.services.harness import (
    DOC,
    OTHER_TENANT_OWNER,
    OUTSIDER,
    OWNER,
    READER,
    build_harness,
    drain,
    submit,
)


async def test_a_submission_is_accepted_and_queued(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    assert result.state is VersionState.DISCOVERED and not result.unchanged
    version = await h.metadata.get_version("tenant-a", result.version_id)
    assert version.document_id == result.document_id
    assert await h.metadata.get_acl("tenant-a", result.version_id) == frozenset({"g:staff"})
    assert (await h.queue.lease(30)) is not None


async def test_only_knowledge_owners_may_submit_inspect_or_delete(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    with pytest.raises(AuthorizationError):
        await submit(h, principal=READER)
    with pytest.raises(AuthorizationError):
        await h.service.get_document(READER, result.document_id)
    with pytest.raises(AuthorizationError):
        await h.service.get_version(READER, result.document_id, result.version_id)
    with pytest.raises(AuthorizationError):
        await h.service.delete(READER, result.document_id)


async def test_the_default_acl_is_the_uploader_alone(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await h.service.submit(
        OWNER, source_id="wiki", external_key="k", mime_type="text/plain", data=b"hello there"
    )
    assert await h.metadata.get_acl("tenant-a", result.version_id) == frozenset({"u:owner"})


async def test_access_cannot_be_granted_beyond_the_uploaders_reach(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    with pytest.raises(AuthorizationError):
        await submit(h, acl=["g:finance"])
    with pytest.raises(AuthorizationError):
        await submit(h, acl=["u:someone-else"])
    with pytest.raises(InvalidRequestError):
        await submit(h, acl=["not-a-principal"])


@pytest.mark.parametrize(
    ("data", "mime", "error"),
    [
        (b"", "text/markdown", InvalidRequestError),
        (b"x" * 600, "text/markdown", PayloadTooLargeError),
        (b"%PDF-1.7 ...", "application/pdf", UnsupportedMediaError),
        (b"#!/bin/sh\nrm -rf /", "text/plain", UnsupportedMediaError),
        (b"MZ\x90\x00", "text/plain", UnsupportedMediaError),
        (b"a\x00b", "text/plain", UnsupportedMediaError),
        (b"\xff\xfe\xfa", "text/plain", UnsupportedMediaError),
    ],
)
async def test_unacceptable_content_never_reaches_storage(
    tmp_path: Path, data: bytes, mime: str, error: type[Exception]
) -> None:
    h = build_harness(tmp_path, limits=IngestionLimits(max_document_bytes=500))
    with pytest.raises(error):
        await submit(h, data, mime=mime)
    assert await h.queue.lease(1) is None
    assert not (tmp_path / "blobs").exists() or not any((tmp_path / "blobs").rglob("*"))


async def test_resubmitting_published_content_changes_nothing(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    first = await submit(h)
    await drain(h)
    second = await submit(h)
    assert second.version_id == first.version_id
    assert second.unchanged and second.state is VersionState.PUBLISHED
    assert await h.queue.lease(1) is None


async def test_resubmitting_while_in_flight_does_not_queue_twice(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    first = await submit(h)
    second = await submit(h)
    assert second.version_id == first.version_id
    assert await drain(h) == 1


async def test_different_content_is_a_new_version_of_the_same_document(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    first = await submit(h)
    second = await submit(h, DOC + b"\nA new closing paragraph.\n")
    assert second.document_id == first.document_id
    assert second.version_id != first.version_id


async def test_a_different_key_is_a_different_document(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    assert (await submit(h, key="a.md")).document_id != (await submit(h, key="b.md")).document_id


async def test_a_changed_acl_is_a_new_version(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    narrow = await submit(h, acl=["u:owner"])
    wide = await submit(h, acl=["g:staff"])
    assert narrow.document_id == wide.document_id
    assert narrow.version_id != wide.version_id


async def test_tenants_cannot_see_each_others_documents(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    with pytest.raises(NotFoundError):
        await h.service.get_document(OTHER_TENANT_OWNER, result.document_id)
    with pytest.raises(NotFoundError):
        await h.service.delete(OTHER_TENANT_OWNER, result.document_id)
    # even the same bytes from another tenant become a different document and version
    other = await h.service.submit(
        OTHER_TENANT_OWNER,
        source_id="wiki",
        external_key="guide.md",
        mime_type="text/markdown",
        data=DOC,
    )
    assert other.version_id != result.version_id


async def test_a_version_must_belong_to_the_document_in_the_request(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    first = await submit(h, key="a.md")
    second = await submit(h, key="b.md")
    with pytest.raises(NotFoundError):
        await h.service.get_version(OWNER, first.document_id, second.version_id)


async def test_an_unrelated_group_member_cannot_widen_access(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    outsider_owner = OUTSIDER.model_copy(update={"roles": frozenset({"knowledge_owner"})})
    with pytest.raises(AuthorizationError):
        await submit(h, principal=outsider_owner, acl=["g:staff"])
