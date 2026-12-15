"""Every MetadataStore adapter must pass these. They define the access recheck."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from rag_platform.domain.documents import Document, DocumentVersion, VersionState
from rag_platform.ports.errors import ConflictError, InvalidRequestError, NotFoundError
from rag_platform.ports.metadata_store import MetadataStore
from tests.helpers import SHA_B, STAFF, TENANT_A, TENANT_B, make_document, make_version

MakeStore = Callable[[], MetadataStore]
PIPELINE = [
    VersionState.PARSED,
    VersionState.CHUNKED,
    VersionState.EMBEDDED,
    VersionState.INDEXED,
]


async def _with_document(store: MetadataStore) -> MetadataStore:
    await store.upsert_document(make_document())
    return store


async def _indexed_version(
    store: MetadataStore, version_id: str = "v1", acl: frozenset[str] = STAFF
) -> DocumentVersion:
    version = await store.put_version(make_version(version_id), acl)
    for state in PIPELINE:
        version = await store.transition_version(TENANT_A, version_id, state)
    return version


async def test_document_round_trip(make_metadata_store: MakeStore) -> None:
    store = make_metadata_store()
    stored = await store.upsert_document(make_document())
    assert await store.get_document(TENANT_A, "doc-1") == stored


async def test_documents_are_tenant_scoped(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    with pytest.raises(NotFoundError):
        await store.get_document(TENANT_B, "doc-1")


async def test_upsert_never_changes_the_active_version(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    updated = Document(
        document_id="doc-1",
        tenant_id=TENANT_A,
        source_id="renamed-source",
        external_key="key-1",
        active_version_id="forged",
    )
    stored = await store.upsert_document(updated)
    assert stored.active_version_id == "v1"
    assert stored.source_id == "renamed-source"


async def test_a_version_needs_an_existing_document(make_metadata_store: MakeStore) -> None:
    with pytest.raises(NotFoundError):
        await make_metadata_store().put_version(make_version(), STAFF)


async def test_a_version_needs_a_non_empty_acl(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    with pytest.raises(InvalidRequestError):
        await store.put_version(make_version(), frozenset())


async def test_new_versions_must_start_discovered(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    advanced = make_version().model_copy(update={"state": VersionState.INDEXED})
    with pytest.raises(InvalidRequestError):
        await store.put_version(advanced, STAFF)


async def test_put_version_is_idempotent_and_immutable(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    first = await store.put_version(make_version(), STAFF)
    assert await store.put_version(make_version(), STAFF) == first
    with pytest.raises(ConflictError):
        await store.put_version(make_version(sha=SHA_B), STAFF)
    with pytest.raises(ConflictError):
        await store.put_version(make_version(), frozenset({"g:other"}))


async def test_acl_is_tenant_scoped(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await store.put_version(make_version(), STAFF)
    assert await store.get_acl(TENANT_A, "v1") == STAFF
    with pytest.raises(NotFoundError):
        await store.get_acl(TENANT_B, "v1")


async def test_state_machine_is_enforced(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await store.put_version(make_version(), STAFF)
    with pytest.raises(ConflictError):
        await store.transition_version(TENANT_A, "v1", VersionState.INDEXED)
    moved = await store.transition_version(TENANT_A, "v1", VersionState.PARSED)
    assert moved.state is VersionState.PARSED
    again = await store.transition_version(TENANT_A, "v1", VersionState.PARSED)
    assert again.state is VersionState.PARSED


async def test_publish_and_supersede_cannot_be_forced(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    with pytest.raises(ConflictError):
        await store.transition_version(TENANT_A, "v1", VersionState.PUBLISHED)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    with pytest.raises(ConflictError):
        await store.transition_version(TENANT_A, "v1", VersionState.SUPERSEDED)


async def test_only_an_indexed_version_can_be_published(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await store.put_version(make_version(), STAFF)
    with pytest.raises(ConflictError):
        await store.publish_version(TENANT_A, "doc-1", "v1")


async def test_publishing_supersedes_the_previous_version(
    make_metadata_store: MakeStore,
) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store, "v1")
    await store.publish_version(TENANT_A, "doc-1", "v1")
    await _indexed_version(store, "v2")
    await store.publish_version(TENANT_A, "doc-1", "v2")
    assert (await store.get_version(TENANT_A, "v1")).state is VersionState.SUPERSEDED
    assert (await store.get_version(TENANT_A, "v2")).state is VersionState.PUBLISHED
    assert (await store.get_document(TENANT_A, "doc-1")).active_version_id == "v2"


async def test_publish_is_idempotent(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    await store.publish_version(TENANT_A, "doc-1", "v1")
    assert (await store.get_version(TENANT_A, "v1")).state is VersionState.PUBLISHED


async def test_authorize_returns_only_the_active_version_the_caller_may_see(
    make_metadata_store: MakeStore,
) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store, "v1")
    await store.publish_version(TENANT_A, "doc-1", "v1")
    await _indexed_version(store, "v2")
    await store.publish_version(TENANT_A, "doc-1", "v2")
    allowed = await store.authorize_versions(TENANT_A, STAFF, ["v1", "v2", "missing"])
    assert allowed == frozenset({"v2"})
    assert await store.authorize_versions(TENANT_A, frozenset({"u:nobody"}), ["v2"]) == frozenset()
    assert await store.authorize_versions(TENANT_B, STAFF, ["v2"]) == frozenset()
    assert await store.authorize_versions(TENANT_A, STAFF, []) == frozenset()


async def test_unpublished_versions_are_never_authorized(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    assert await store.authorize_versions(TENANT_A, STAFF, ["v1"]) == frozenset()


async def test_tombstoning_a_document_removes_access(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    await store.tombstone_document(TENANT_A, "doc-1")
    await store.tombstone_document(TENANT_A, "doc-1")
    assert (await store.get_version(TENANT_A, "v1")).state is VersionState.TOMBSTONED
    assert (await store.get_document(TENANT_A, "doc-1")).active_version_id is None
    assert await store.authorize_versions(TENANT_A, STAFF, ["v1"]) == frozenset()


async def test_tombstoning_the_active_version_clears_the_pointer(
    make_metadata_store: MakeStore,
) -> None:
    store = await _with_document(make_metadata_store())
    await _indexed_version(store)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    await store.transition_version(TENANT_A, "v1", VersionState.TOMBSTONED)
    assert (await store.get_document(TENANT_A, "doc-1")).active_version_id is None
    assert await store.authorize_versions(TENANT_A, STAFF, ["v1"]) == frozenset()


async def test_tombstoning_an_unknown_document_is_not_found(
    make_metadata_store: MakeStore,
) -> None:
    with pytest.raises(NotFoundError):
        await make_metadata_store().tombstone_document(TENANT_A, "nope")


async def test_versions_are_listed_for_their_document_only(make_metadata_store: MakeStore) -> None:
    store = await _with_document(make_metadata_store())
    await store.upsert_document(make_document(document_id="doc-2"))
    await store.put_version(make_version("v1"), STAFF)
    await store.put_version(make_version("v2", sha=SHA_B), STAFF)
    await store.put_version(make_version("v3", document_id="doc-2"), STAFF)
    listed = await store.list_versions(TENANT_A, "doc-1")
    assert [version.version_id for version in listed] == ["v1", "v2"]
    with pytest.raises(NotFoundError):
        await store.list_versions(TENANT_B, "doc-1")


async def test_failure_reason_is_recorded_and_cleared_on_replay(
    make_metadata_store: MakeStore,
) -> None:
    store = await _with_document(make_metadata_store())
    await store.put_version(make_version(), STAFF)
    failed = await store.transition_version(
        TENANT_A, "v1", VersionState.FAILED, failure_reason="ParseError"
    )
    assert failed.state is VersionState.FAILED
    assert failed.failure_reason == "ParseError"
    replayed = await store.transition_version(TENANT_A, "v1", VersionState.DISCOVERED)
    assert replayed.failure_reason is None
