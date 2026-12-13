"""Every BlobStore adapter must pass these."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from rag_platform.ports.blob_store import BlobRef, BlobStore
from rag_platform.ports.errors import NotFoundError
from tests.helpers import TENANT_A, TENANT_B

MakeStore = Callable[[], BlobStore]


async def test_round_trip(make_blob_store: MakeStore) -> None:
    store = make_blob_store()
    ref = await store.put(TENANT_A, b"hello world")
    assert ref.size == 11
    assert await store.get(ref) == b"hello world"
    assert await store.exists(ref)


async def test_same_bytes_give_the_same_reference(make_blob_store: MakeStore) -> None:
    store = make_blob_store()
    first = await store.put(TENANT_A, b"same bytes")
    second = await store.put(TENANT_A, b"same bytes")
    assert first == second


async def test_empty_content_is_allowed(make_blob_store: MakeStore) -> None:
    store = make_blob_store()
    ref = await store.put(TENANT_A, b"")
    assert await store.get(ref) == b""


async def test_tenants_are_isolated(make_blob_store: MakeStore) -> None:
    store = make_blob_store()
    ref = await store.put(TENANT_A, b"tenant a only")
    foreign = BlobRef(tenant_id=TENANT_B, sha256=ref.sha256, size=ref.size)
    assert not await store.exists(foreign)
    with pytest.raises(NotFoundError):
        await store.get(foreign)


async def test_delete_is_idempotent(make_blob_store: MakeStore) -> None:
    store = make_blob_store()
    ref = await store.put(TENANT_A, b"short lived")
    await store.delete(ref)
    await store.delete(ref)
    assert not await store.exists(ref)
    with pytest.raises(NotFoundError):
        await store.get(ref)
